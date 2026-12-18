from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from statistics import median

FIELDS = {b"Detail", b"FeedLength", b"FileName", b"RecordTime", b"WorkCount", b"WorkMode", b"WorkTime"}
UNNAMED_RAW = {"Ch?a ??t tên", "Chưa đặt tên"}
UNNAMED = "UNNAMED"
LONG_CUT_S = 600
DAY_SHIFT = "Ngày 07:10-19:10"
NIGHT_SHIFT = "Đêm 19:10-07:10"
DAY_START = 7 * 3600 + 10 * 60
NIGHT_START = 19 * 3600 + 10 * 60
SHIFTS = (
    (DAY_SHIFT, DAY_START, NIGHT_START),
    (NIGHT_SHIFT, NIGHT_START, DAY_START),
)
THREE_SHIFTS = (
    ("Ca 1 06:00-14:00", 6 * 3600, 14 * 3600),
    ("Ca 2 14:00-22:00", 14 * 3600, 22 * 3600),
    ("Ca 3 22:00-06:00", 22 * 3600, 6 * 3600),
)
ADMIN_END = 16 * 3600 + 10 * 60
REPORT_WINDOWS = {"admin": (DAY_START, ADMIN_END)}
VALID_WINDOWS = ("full", "two_shifts", "admin")
GAP_BUCKETS = (
    ("<1 min (handling)", 0, 60),
    ("1-3 min (load/wait)", 60, 180),
    ("3-10 min (short stop)", 180, 600),
    ("10-60 min (break/setup)", 600, 3600),
    (">60 min (shift stop)", 3600, None),
)
CHANGEOVER_MAX_S = 3600
PAIR_THRESHOLD = 650
PAIR_THRESHOLDS = {"EM_06": 650, "EM_07": 650}
# Vamp machines EM_06/EM_07: 880V16* models count 1 pair per 4 pieces.
VAMP_DIV4_MACHINES = {"EM_06", "EM_07"}
VAMP_DIV4_MODEL_PREFIX = "880V16"
MACHINE_START_DATES = {"EM_07": "2026-10-23"}


def machine_key(machine: str) -> str:
    return (machine or "").strip().upper().replace("-", "_")


def pair_threshold(machine: str) -> int:
    return PAIR_THRESHOLDS.get(machine_key(machine), PAIR_THRESHOLD)


def machine_date_range(machine: str) -> tuple[str | None, str | None]:
    start = MACHINE_START_DATES.get(machine_key(machine))
    return (start, date.today().isoformat()) if start else (None, None)


def pair_divisor(pieces: float, threshold: int = PAIR_THRESHOLD) -> int:
    return 4 if (pieces or 0) / 2 > threshold else 2


def to_pairs(pieces: float, threshold: int = PAIR_THRESHOLD) -> float:
    if threshold <= 0:
        return 0.0
    return (pieces or 0) / pair_divisor(pieces, threshold)


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _hms(text: str) -> int | None:
    try:
        hour, minute, second = (int(part) for part in text.split(":"))
    except (ValueError, AttributeError):
        return None
    return hour * 3600 + minute * 60 + second


def _safe_float(raw: bytes | None) -> float:
    try:
        return float(raw or b"0")
    except ValueError:
        return 0.0


def _parse_parts(detail: bytes) -> tuple[tuple[str, int], ...]:
    try:
        payload = json.loads(_decode(detail))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return ()
    parts = []
    for row in payload.get("data") or []:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            try:
                parts.append((str(row[0]), int(row[1])))
            except (TypeError, ValueError):
                continue
    return tuple(parts)


def normalize_model(raw: str) -> str:
    text = re.sub(r"\s+", " ", raw).strip()
    if text in UNNAMED_RAW or not text:
        return UNNAMED
    return text.upper()


@dataclass(frozen=True)
class Cycle:
    day: str
    file_day: str
    seq: int
    time: str
    second: int
    model_raw: str
    model: str
    mode: str
    pieces: float
    cut_s: float
    feed_mm: float
    parts: tuple[tuple[str, int], ...]
    flags: tuple[str, ...]
    pairs: float = 0.0

    @property
    def end_s(self) -> int:
        return self.second

    @property
    def effective_cut_s(self) -> float:
        if -86400 < self.cut_s < 0:
            return self.cut_s + 86400
        return max(self.cut_s, 0.0)

    @property
    def start_s(self) -> int:
        return int(self.second - self.effective_cut_s)

    @property
    def sort_key(self) -> tuple[str, int]:
        return (self.file_day, self.second)

    @property
    def end_abs(self) -> float:
        return _absolute_second(self.file_day, self.second)

    @property
    def start_abs(self) -> float:
        return self.end_abs - self.effective_cut_s


DAY_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")


def _normalize_day(stem: str) -> str | None:
    match = DAY_RE.match(stem)
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def _filter_day(value: str | None) -> str | None:
    return date.fromisoformat(value).isoformat() if value else None


def production_day(file_day: str, second: int) -> str:
    if second < DAY_START:
        return (date.fromisoformat(file_day) - timedelta(days=1)).isoformat()
    return file_day


def production_hour(second: int) -> int:
    offset = second - DAY_START
    if offset < 0:
        offset += 86400
    return offset // 3600


def _absolute_second(file_day: str, second: int | float) -> float:
    return date.fromisoformat(file_day).toordinal() * 86400 + second


def _with_pairs(
    cycles: list[Cycle], threshold: int = PAIR_THRESHOLD, vamp_div4: bool = False
) -> list[Cycle]:
    if threshold <= 0:
        return [replace(cycle, pairs=0.0) for cycle in cycles]
    day_pieces: dict[str, float] = defaultdict(float)
    for cycle in cycles:
        day_pieces[cycle.day] += cycle.pieces
    divisors = {day: pair_divisor(pieces, threshold) for day, pieces in day_pieces.items()}

    def pairs_of(cycle: Cycle) -> float:
        if vamp_div4 and cycle.model.upper().startswith(VAMP_DIV4_MODEL_PREFIX):
            return cycle.pieces / 4
        return cycle.pieces / divisors[cycle.day]

    return [replace(cycle, pairs=pairs_of(cycle)) for cycle in cycles]


def load_cycles(
    worklog_dir: Path, threshold: int = PAIR_THRESHOLD, vamp_div4: bool = False
) -> list[Cycle]:
    cycles: list[Cycle] = []
    for path in sorted(worklog_dir.rglob("*.dat")):
        file_day = _normalize_day(path.stem)
        if not file_day:
            continue
        text = path.read_bytes()
        seq = 0
        for line in text.splitlines():
            tokens = line.split(b"\t")
            fields: dict[bytes, bytes] = {}
            for index in range(0, len(tokens) - 1):
                key = tokens[index].strip()
                if key in FIELDS:
                    fields[key] = tokens[index + 1]
            if b"RecordTime" not in fields:
                continue
            record_time = _decode(fields[b"RecordTime"]).strip()
            second = _hms(record_time)
            if second is None:
                continue
            seq += 1
            model_raw = _decode(fields.get(b"FileName", b"")).strip()
            model = normalize_model(model_raw)
            pieces = _safe_float(fields.get(b"WorkCount"))
            cut_s = _safe_float(fields.get(b"WorkTime"))
            feed_mm = _safe_float(fields.get(b"FeedLength"))
            parts = _parse_parts(fields[b"Detail"]) if b"Detail" in fields else ()
            flags = []
            if cut_s < 0:
                flags.append("NEGATIVE_CUT_TIME")
            if cut_s > LONG_CUT_S:
                flags.append("LONG_CUT")
            if feed_mm <= 0:
                flags.append("ZERO_FEED")
            if not parts:
                flags.append("NO_PART_DETAIL")
            if model == UNNAMED:
                flags.append("UNNAMED_MODEL")
            if pieces <= 0:
                flags.append("NO_PIECES")
            cycles.append(
                Cycle(
                    day=production_day(file_day, second),
                    file_day=file_day,
                    seq=seq,
                    time=record_time,
                    second=second,
                    model_raw=model_raw,
                    model=model,
                    mode=_decode(fields.get(b"WorkMode", b"")).strip(),
                    pieces=pieces,
                    cut_s=cut_s,
                    feed_mm=feed_mm,
                    parts=parts,
                    flags=tuple(flags),
                )
            )
    return _with_pairs(cycles, threshold, vamp_div4=vamp_div4)


def load_cycles_db(db_path: Path, threshold: int = PAIR_THRESHOLD, machine: str | None = None) -> list[Cycle]:
    query = "SELECT * FROM cycles"
    params: tuple = ()
    if machine:
        query += " WHERE machine = ? ORDER BY file_day, seq"
        params = (machine_key(machine),)
    else:
        query += " ORDER BY file_day, seq"
    try:
        con = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True, timeout=5.0)
    except sqlite3.OperationalError:
        con = sqlite3.connect(db_path, timeout=5.0)
    try:
        tables = {
            row[0]
            for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        m_key = machine_key(machine or "")
        use_done_info = "done_info" in tables and (
            "cycles" not in tables or (m_key.startswith("EM_") and m_key not in ("EM_06", "EM_07"))
        )
        if use_done_info:
            from .awc_to_db import load_awc_cycles

            return load_awc_cycles(Path(db_path), threshold=threshold, machine=machine or "EM_02")
        con.row_factory = sqlite3.Row
        rows = con.execute(query, params).fetchall()
    finally:
        con.close()
    cycles = []
    for row in rows:
        try:
            parts = tuple((str(item[0]), int(item[1])) for item in json.loads(row["parts"] or "[]"))
        except (TypeError, ValueError, json.JSONDecodeError):
            parts = ()
        try:
            flags = tuple(json.loads(row["flags"] or "[]"))
        except (TypeError, json.JSONDecodeError):
            flags = ()
        cycles.append(
            Cycle(
                day=row["day"],
                file_day=row["file_day"],
                seq=row["seq"],
                time=row["record_time"],
                second=row["record_second"],
                model_raw=row["model_raw"],
                model=row["model"],
                mode=row["mode"],
                pieces=row["pieces"],
                cut_s=row["cut_s"],
                feed_mm=row["feed_mm"],
                parts=parts,
                flags=flags,
            )
        )
    return _with_pairs(
        cycles, threshold, vamp_div4=machine_key(machine or "") in VAMP_DIV4_MACHINES
    )


@dataclass
class Gap:
    day: str
    start: str
    end: str
    seconds: float
    prev_model: str
    next_model: str
    start_at: str
    end_at: str

    @property
    def changeover(self) -> bool:
        return self.prev_model != self.next_model


class NoWorklogRecordsError(ValueError):
    pass


@dataclass
class DayStats:
    day: str
    cycles: int = 0
    pieces: float = 0.0
    pairs_total: float = 0.0
    cut_s: float = 0.0
    feed_mm: float = 0.0
    window_s: float = 0.0
    idle_s: float = 0.0
    first: str = ""
    last: str = ""
    cycle_times: list[float] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)
    layers: list[int] = field(default_factory=list)
    pair_threshold: int = PAIR_THRESHOLD

    @property
    def weekday(self) -> str:
        return date.fromisoformat(self.day).strftime("%a")

    @property
    def cut_utilization(self) -> float | None:
        return self.cut_s / self.window_s if self.window_s > 0 else None

    @property
    def pairs(self) -> float:
        if self.pair_threshold <= 0:
            return 0.0
        return self.pairs_total if self.pairs_total or not self.pieces else to_pairs(self.pieces, self.pair_threshold)

    @property
    def pairs_per_cut_hour(self) -> float | None:
        return self.pairs / (self.cut_s / 3600) if self.cut_s > 0 else None

    @property
    def pairs_per_window_hour(self) -> float | None:
        return self.pairs / (self.window_s / 3600) if self.window_s > 0 else None

    @property
    def pieces_per_cycle(self) -> float | None:
        return self.pieces / self.cycles if self.cycles else None

    @property
    def pieces_per_cut_hour(self) -> float | None:
        return self.pieces / (self.cut_s / 3600) if self.cut_s > 0 else None

    @property
    def pieces_per_window_hour(self) -> float | None:
        return self.pieces / (self.window_s / 3600) if self.window_s > 0 else None

    @property
    def avg_cycle_s(self) -> float | None:
        return median(self.cycle_times) if self.cycle_times else None

    @property
    def mm_per_piece(self) -> float | None:
        return self.feed_mm / self.pieces if self.pieces > 0 and self.feed_mm > 0 else None

    @property
    def biggest_gap(self) -> Gap | None:
        return max(self.gaps, key=lambda gap: gap.seconds) if self.gaps else None

    @property
    def idle_over_5min_s(self) -> float:
        return sum(gap.seconds for gap in self.gaps if gap.seconds >= 300)


def _stamp(cycle: Cycle) -> str:
    return cycle.time if cycle.file_day == cycle.day else f"{cycle.time}(+1)"


def cycle_layer(cycle: Cycle) -> int | None:
    if cycle.mode.startswith("AWC-L"):
        try:
            return int(cycle.mode[5:])
        except ValueError:
            return None
    return None


def layers_of(items: list[Cycle]) -> list[int]:
    return sorted({layer for cycle in items if (layer := cycle_layer(cycle)) is not None})


def build_daily(cycles: list[Cycle], threshold: int = PAIR_THRESHOLD) -> dict[str, DayStats]:
    by_day: dict[str, list[Cycle]] = defaultdict(list)
    for cycle in cycles:
        by_day[cycle.day].append(cycle)
    days: dict[str, DayStats] = {}
    for day, items in sorted(by_day.items()):
        items.sort(key=lambda cycle: cycle.sort_key)
        stats = DayStats(day=day, first=_stamp(items[0]), last=_stamp(items[-1]), pair_threshold=threshold)
        for cycle in items:
            stats.cycles += 1
            stats.pieces += cycle.pieces
            stats.pairs_total += cycle.pairs
            stats.cut_s += cycle.effective_cut_s
            stats.feed_mm += cycle.feed_mm
            if cycle.effective_cut_s > 0:
                stats.cycle_times.append(cycle.effective_cut_s)
        stats.layers = layers_of(items)
        window_start = min(cycle.start_abs for cycle in items)
        stats.window_s = max(max(cycle.end_abs for cycle in items) - window_start, 0)
        stats.idle_s = max(stats.window_s - stats.cut_s, 0.0)
        for previous, current in zip(items, items[1:]):
            start_abs = previous.end_abs
            end_abs = current.start_abs
            gap_s = end_abs - start_abs
            if gap_s <= 0:
                continue
            stats.gaps.append(
                Gap(
                    day=day,
                    start=_stamp(previous),
                    end=f"{_clock(current.start_s)}{'(+1)' if current.file_day != current.day else ''}",
                    seconds=float(gap_s),
                    prev_model=previous.model,
                    next_model=current.model,
                    start_at=_absolute_stamp(start_abs),
                    end_at=_absolute_stamp(end_abs),
                )
            )
        days[day] = stats
    return days


def _clock(second: int) -> str:
    second = int(second) % 86400
    return f"{second // 3600:02d}:{second % 3600 // 60:02d}:{second % 60:02d}"


def _absolute_stamp(value: float) -> str:
    ordinal = int(value // 86400)
    return f"{date.fromordinal(ordinal).isoformat()} {_clock(value % 86400)}"


def build_hourly(cycles: list[Cycle]) -> list[dict]:
    rows = []
    for hour in range(24):
        items = [cycle for cycle in cycles if production_hour(cycle.second) == hour]
        pieces = sum(cycle.pieces for cycle in items)
        pairs = sum(cycle.pairs for cycle in items)
        cut_s = sum(cycle.effective_cut_s for cycle in items)
        rows.append(
            {
                "hour": (hour + DAY_START // 3600) % 24,
                "cycles": len(items),
                "pieces": pieces,
                "pairs": pairs,
                "cut_s": cut_s,
                "pieces_per_cut_hour": pieces / (cut_s / 3600) if cut_s else None,
                "pairs_per_cut_hour": pairs / (cut_s / 3600) if cut_s else None,
            }
        )
    return rows


def build_daily_hourly(cycles: list[Cycle]) -> dict[str, list[dict]]:
    by_day: dict[str, dict[int, list[Cycle]]] = defaultdict(lambda: defaultdict(list))
    for cycle in cycles:
        by_day[cycle.day][production_hour(cycle.second)].append(cycle)
    result: dict[str, list[dict]] = {}
    for day, hours in by_day.items():
        rows = []
        for hour in sorted(hours):
            items = sorted(hours[hour], key=lambda cycle: cycle.sort_key)
            cut_s = sum(cycle.effective_cut_s for cycle in items)
            pieces = sum(cycle.pieces for cycle in items)
            pairs = sum(cycle.pairs for cycle in items)
            window_s = max(max(cycle.end_abs for cycle in items) - min(cycle.start_abs for cycle in items), 0.0) if len(items) > 1 else 0.0
            model_groups: dict[str, list[Cycle]] = defaultdict(list)
            for cycle in items:
                model_groups[cycle.model].append(cycle)
            models = []
            for key, group in sorted(
                model_groups.items(),
                key=lambda pair: sum(cycle.pieces for cycle in pair[1]),
                reverse=True,
            )[:2]:
                display = "UNNAMED (Chưa đặt tên)" if key == UNNAMED else group[0].model_raw
                models.append(
                    {
                        "model": display,
                        "cycles": len(group),
                        "pieces": sum(cycle.pieces for cycle in group),
                    }
                )
            rows.append(
                {
                    "hour": (hour + DAY_START // 3600) % 24,
                    "cycles": len(items),
                    "pieces": pieces,
                    "pairs": pairs,
                    "cut_s": cut_s,
                    "first": _stamp(items[0]),
                    "last": _stamp(items[-1]),
                    "window_s": window_s,
                    "layers": layers_of(items),
                    "models": models,
                    "pieces_per_cut_hour": pieces / (cut_s / 3600) if cut_s else None,
                    "pairs_per_cut_hour": pairs / (cut_s / 3600) if cut_s else None,
                }
            )
        result[day] = rows
    return result


def shift_label(second: int, shifts=SHIFTS) -> str:
    clock = second % 86400
    for label, start, end in shifts:
        if start <= end:
            if start <= clock < end:
                return label
        elif clock >= start or clock < end:
            return label
    return "?"


def shift_day(cycle: Cycle) -> str:
    return cycle.day


def build_shifts(cycles: list[Cycle], shifts=SHIFTS) -> list[dict]:
    buckets = {label: {"shift": label, "cycles": 0, "pieces": 0.0, "pairs": 0.0, "cut_s": 0.0, "days": set()} for label, _, _ in shifts}
    for cycle in cycles:
        bucket = buckets[shift_label(cycle.second, shifts)]
        bucket["cycles"] += 1
        bucket["pieces"] += cycle.pieces
        bucket["pairs"] += cycle.pairs
        bucket["cut_s"] += cycle.effective_cut_s
        bucket["days"].add(shift_day(cycle))
    rows = []
    for label, _, _ in shifts:
        bucket = buckets[label]
        active_days = len(bucket["days"])
        rows.append(
            {
                "shift": label,
                "active_days": active_days,
                "cycles": bucket["cycles"],
                "pieces": bucket["pieces"],
                "pairs": bucket["pairs"],
                "cut_s": bucket["cut_s"],
                "pieces_per_active_day": bucket["pieces"] / active_days if active_days else None,
                "pairs_per_active_day": bucket["pairs"] / active_days if active_days else None,
                "pieces_per_cut_hour": bucket["pieces"] / (bucket["cut_s"] / 3600) if bucket["cut_s"] else None,
                "pairs_per_cut_hour": bucket["pairs"] / (bucket["cut_s"] / 3600) if bucket["cut_s"] else None,
            }
        )
    return rows


def _shift_window_s(items: list[Cycle], day: str, label: str) -> float:
    if label.startswith("Ca 1"):
        segments = (
            [c for c in items if c.file_day == day],
            [c for c in items if c.file_day != day],
        )
        return sum(
            max(max(c.end_abs for c in seg) - min(c.start_abs for c in seg), 0.0)
            for seg in segments
            if seg
        )
    return max(max(c.end_abs for c in items) - min(c.start_abs for c in items), 0.0)


def build_daily_shifts(cycles: list[Cycle], shifts=SHIFTS) -> dict[str, list[dict]]:
    by_day: dict[str, list[Cycle]] = defaultdict(list)
    for cycle in cycles:
        by_day[cycle.day].append(cycle)
    result: dict[str, list[dict]] = {}
    for day, items in sorted(by_day.items()):
        grouped: dict[str, list[Cycle]] = defaultdict(list)
        for cycle in items:
            grouped[shift_label(cycle.second, shifts)].append(cycle)
        rows = []
        for label, _, _ in shifts:
            shift_items = sorted(grouped.get(label, []), key=lambda cycle: cycle.sort_key)
            if not shift_items:
                continue
            pieces = sum(cycle.pieces for cycle in shift_items)
            pairs = sum(cycle.pairs for cycle in shift_items)
            cut_s = sum(cycle.effective_cut_s for cycle in shift_items)
            window_s = _shift_window_s(shift_items, day, label)
            rows.append(
                {
                    "shift": label,
                    "first": _stamp(shift_items[0]),
                    "last": _stamp(shift_items[-1]),
                    "cycles": len(shift_items),
                    "pieces": pieces,
                    "pairs": pairs,
                    "cut_s": cut_s,
                    "window_s": window_s,
                    "layers": layers_of(shift_items),
                    "cut_utilization": cut_s / window_s if window_s else None,
                    "pairs_per_cut_hour": pairs / (cut_s / 3600) if cut_s else None,
                }
            )
        result[day] = rows
    return result


def build_models(cycles: list[Cycle]) -> list[dict]:
    groups: dict[str, list[Cycle]] = defaultdict(list)
    for cycle in cycles:
        groups[cycle.model].append(cycle)
    total_pieces = sum(cycle.pieces for cycle in cycles) or 1.0
    rows = []
    for model, items in groups.items():
        pieces = sum(cycle.pieces for cycle in items)
        pairs = sum(cycle.pairs for cycle in items)
        feed_mm = sum(cycle.feed_mm for cycle in items)
        cut_s = sum(cycle.effective_cut_s for cycle in items)
        labels = Counter(cycle.model_raw for cycle in items)
        display = "UNNAMED (Chưa đặt tên)" if model == UNNAMED else labels.most_common(1)[0][0]
        rows.append(
            {
                "model": display,
                "key": model,
                "cycles": len(items),
                "pieces": pieces,
                "pairs": pairs,
                "share_pct": pieces / total_pieces * 100,
                "pieces_per_cycle": pieces / len(items),
                "feed_m": feed_mm / 1000,
                "mm_per_piece": feed_mm / pieces if pieces else None,
                "cut_s": cut_s,
                "pieces_per_cut_hour": pieces / (cut_s / 3600) if cut_s else None,
                "cyclic_variants": len(labels),
            }
        )
    return sorted(rows, key=lambda row: row["pieces"], reverse=True)


def build_gap_buckets(days: dict[str, DayStats]) -> list[dict]:
    gaps = [gap for stats in days.values() for gap in stats.gaps]
    rows = []
    for label, low, high in GAP_BUCKETS:
        items = [gap for gap in gaps if gap.seconds >= low and (high is None or gap.seconds < high)]
        rows.append(
            {
                "bucket": label,
                "count": len(items),
                "hours": sum(gap.seconds for gap in items) / 3600,
                "changeovers": sum(1 for gap in items if gap.changeover),
            }
        )
    return rows


def build_changeovers(days: dict[str, DayStats]) -> dict:
    gaps = [gap for stats in days.values() for gap in stats.gaps if gap.seconds < CHANGEOVER_MAX_S]
    change = [gap for gap in gaps if gap.changeover]
    same = [gap for gap in gaps if not gap.changeover]
    return {
        "changeover_count": len(change),
        "changeover_hours": sum(gap.seconds for gap in change) / 3600,
        "median_changeover_s": median([gap.seconds for gap in change]) if change else None,
        "same_model_count": len(same),
        "same_model_hours": sum(gap.seconds for gap in same) / 3600,
        "median_same_model_s": median([gap.seconds for gap in same]) if same else None,
    }


def top_gaps(days: dict[str, DayStats], limit: int = 15) -> list[Gap]:
    gaps = [gap for stats in days.values() for gap in stats.gaps]
    return sorted(gaps, key=lambda gap: gap.seconds, reverse=True)[:limit]


def gaps_by_day(days: dict[str, DayStats], min_seconds: int = 180) -> dict[str, list[Gap]]:
    rows = {}
    for day, stats in days.items():
        gaps = sorted(
            (gap for gap in stats.gaps if gap.seconds >= min_seconds),
            key=lambda gap: gap.start_at,
        )
        if gaps:
            rows[day] = gaps
    return rows


def build_summary(cycles: list[Cycle], days: dict[str, DayStats]) -> dict:
    active_days = len(days)
    first_day = min(days) if days else None
    last_day = max(days) if days else None
    calendar_days = 0
    if first_day and last_day:
        calendar_days = (date.fromisoformat(last_day) - date.fromisoformat(first_day)).days + 1
    total_pieces = sum(cycle.pieces for cycle in cycles)
    total_pairs = sum(cycle.pairs for cycle in cycles)
    total_cut_s = sum(cycle.effective_cut_s for cycle in cycles)
    total_window_s = sum(stats.window_s for stats in days.values())
    total_feed_mm = sum(cycle.feed_mm for cycle in cycles)
    cycle_times = [cycle.effective_cut_s for cycle in cycles if cycle.effective_cut_s > 0]
    pieces_per_cycle = [cycle.pieces for cycle in cycles if cycle.pieces > 0]
    flags = Counter(flag for cycle in cycles for flag in cycle.flags)
    unnamed_pieces = sum(cycle.pieces for cycle in cycles if cycle.model == UNNAMED)
    return {
        "first_day": first_day,
        "last_day": last_day,
        "calendar_days": calendar_days,
        "active_days": active_days,
        "idle_calendar_days": calendar_days - active_days,
        "cycles": len(cycles),
        "pieces": total_pieces,
        "pairs": total_pairs,
        "cut_hours": total_cut_s / 3600,
        "window_hours": total_window_s / 3600,
        "idle_hours": max(total_window_s - total_cut_s, 0) / 3600,
        "cut_utilization": total_cut_s / total_window_s if total_window_s else None,
        "pieces_per_cut_hour": total_pieces / (total_cut_s / 3600) if total_cut_s else None,
        "pieces_per_active_day": total_pieces / active_days if active_days else None,
        "pieces_per_window_hour": total_pieces / (total_window_s / 3600) if total_window_s else None,
        "pairs_per_cut_hour": total_pairs / (total_cut_s / 3600) if total_cut_s else None,
        "pairs_per_active_day": total_pairs / active_days if active_days else None,
        "pairs_per_window_hour": total_pairs / (total_window_s / 3600) if total_window_s else None,
        "avg_pieces_per_cycle": sum(pieces_per_cycle) / len(pieces_per_cycle) if pieces_per_cycle else None,
        "median_cycle_s": median(cycle_times) if cycle_times else None,
        "p90_cycle_s": _percentile(cycle_times, 0.9),
        "feed_m": total_feed_mm / 1000,
        "mm_per_piece": total_feed_mm / total_pieces if total_pieces else None,
        "unnamed_pieces": unnamed_pieces,
        "unnamed_pct": unnamed_pieces / total_pieces * 100 if total_pieces else 0.0,
        "distinct_models_raw": len({cycle.model_raw for cycle in cycles}),
        "distinct_models": len({cycle.model for cycle in cycles}),
        "data_flags": dict(flags),
    }


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return ordered[index]


def build_weekly(days: dict[str, DayStats]) -> list[dict]:
    groups: dict[str, list[DayStats]] = defaultdict(list)
    for stats in days.values():
        iso_year, iso_week, _ = date.fromisoformat(stats.day).isocalendar()
        groups[f"{iso_year}-W{iso_week:02d}"].append(stats)
    rows = []
    for week in sorted(groups):
        items = groups[week]
        pieces = sum(stats.pieces for stats in items)
        pairs = sum(stats.pairs for stats in items)
        cut_s = sum(stats.cut_s for stats in items)
        window_s = sum(stats.window_s for stats in items)
        rows.append(
            {
                "week": week,
                "active_days": len(items),
                "pieces": pieces,
                "pairs": pairs,
                "cut_hours": cut_s / 3600,
                "cut_utilization": cut_s / window_s if window_s else None,
                "pieces_per_cut_hour": pieces / (cut_s / 3600) if cut_s else None,
                "pairs_per_cut_hour": pairs / (cut_s / 3600) if cut_s else None,
            }
        )
    return rows


def analyze(
    worklog_dir: Path,
    threshold: int = PAIR_THRESHOLD,
    start_date: str | None = None,
    end_date: str | None = None,
    window: str | None = None,
    db_path: Path | None = None,
    machine: str | None = None,
) -> dict:
    start = _filter_day(start_date)
    end = _filter_day(end_date)
    source = (
        load_cycles_db(db_path, threshold, machine)
        if db_path
        else load_cycles(
            worklog_dir, threshold, vamp_div4=machine_key(machine or "") in VAMP_DIV4_MACHINES
        )
    )
    cycles = [
        cycle
        for cycle in source
        if (not start or cycle.day >= start) and (not end or cycle.day <= end)
    ]
    if window and window not in VALID_WINDOWS:
        raise ValueError(f"unknown report window: {window}")
    if window in REPORT_WINDOWS:
        window_start, window_end = REPORT_WINDOWS[window]
        cycles = [cycle for cycle in cycles if window_start <= cycle.second < window_end]
    if not cycles:
        raise NoWorklogRecordsError(f"no worklog records found under {db_path or worklog_dir} for {start or 'all'} -> {end or 'latest'}")
    days = build_daily(cycles, threshold)
    summary = build_summary(cycles, days)
    summary["pair_threshold"] = threshold
    summary["start_date"] = start
    summary["end_date"] = end
    summary["window"] = window or "full"
    summary["worklog"] = str(db_path or worklog_dir)
    return {
        "cycles": cycles,
        "days": days,
        "hourly": build_hourly(cycles),
        "daily_hours": build_daily_hourly(cycles),
        "shifts": build_shifts(cycles),
        "three_shifts": build_shifts(cycles, THREE_SHIFTS),
        "daily_shifts": build_daily_shifts(cycles),
        "daily_three_shifts": build_daily_shifts(cycles, THREE_SHIFTS),
        "models": build_models(cycles),
        "gap_buckets": build_gap_buckets(days),
        "changeovers": build_changeovers(days),
        "top_gaps": top_gaps(days),
        "gaps_by_day": gaps_by_day(days),
        "weekly": build_weekly(days),
        "summary": summary,
    }
