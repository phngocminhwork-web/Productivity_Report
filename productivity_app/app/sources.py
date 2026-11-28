from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .config import DATA_ROOT, ERROR_PATTERNS

DATE_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
OPR_RE = re.compile(r"^\[(\d{1,2})/(\d{1,2}):(\d{1,2}):(\d{1,2}):(\d{1,2})\](.*)$")
APP_LOG_RE = re.compile(r"^(\d{1,2})/(\d{1,2}) (\d{1,2}):(\d{2}):(\d{2}): (.*)$")


@dataclass
class SourceResult:
    source: str
    daily: dict[str, dict[str, Any]] = field(default_factory=dict)
    hourly: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    jobs: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    notes: dict[str, list[str]] = field(default_factory=dict)

    def add_note(self, date: str, note: str) -> None:
        self.notes.setdefault(date, []).append(note)

    def add_daily(self, date: str, **values: Any) -> None:
        target = self.daily.setdefault(date, {"report_date": date})
        for key, value in values.items():
            if value is not None:
                target[key] = value

    def add_hourly(self, date: str, hour: int, **values: Any) -> None:
        source = values.get("source") or self.source
        key = (date, hour, source)
        target = self.hourly.setdefault(
            key,
            {
                "report_date": date,
                "hour": hour,
                "source": source,
                "output_qty": 0.0,
                "good_qty": 0.0,
                "bad_qty": 0.0,
            },
        )
        for name in ("output_qty", "good_qty", "bad_qty"):
            target[name] = float(target.get(name) or 0) + float(values.get(name) or 0)

    def add_job(self, date: str, job_name: str, **values: Any) -> None:
        source = values.get("source") or self.source
        key = (date, job_name, source)
        target = self.jobs.setdefault(
            key,
            {
                "report_date": date,
                "job_name": job_name,
                "source": source,
                "output_qty": 0.0,
                "detail": "",
            },
        )
        target["output_qty"] = float(target.get("output_qty") or 0) + float(values.get("output_qty") or 0)
        if values.get("detail"):
            target["detail"] = values["detail"]

    def add_event(
        self,
        date: str,
        event_time: str,
        event_type: str,
        message: str,
        severity: str = "info",
        source: str | None = None,
    ) -> None:
        self.events.append(
            {
                "report_date": date,
                "event_time": event_time,
                "event_type": event_type,
                "message": message[:1000],
                "severity": severity,
                "source": source or self.source,
            }
        )

    def materialize(self, spec: dict[str, Any]) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
        machine = spec["machine"]
        cut_type = spec["cut_type"]
        daily_rows = []
        for date, values in sorted(self.daily.items()):
            cut_s = as_int(values.get("cut_s"))
            on_s = as_int(values.get("on_s"))
            stop_s = as_int(values.get("stop_s"))
            plan_min = as_int(values.get("plan_min"))
            good = as_float(values.get("good_qty"))
            bad = as_float(values.get("bad_qty"))
            availability, performance, quality, oee = calc_metrics(cut_s, on_s, stop_s, plan_min, good, bad)
            notes = "; ".join(self.notes.get(date, []))
            row = {
                "machine": machine,
                "cut_type": cut_type,
                "report_date": date,
                "cut_s": cut_s,
                "stop_s": stop_s,
                "on_s": on_s,
                "plan_min": plan_min,
                "output_qty": as_float(values.get("output_qty")),
                "good_qty": good,
                "bad_qty": bad,
                "gbos_files": as_int(values.get("gbos_files")),
                "availability": availability,
                "performance": performance,
                "quality": quality,
                "oee": oee,
                "source": values.get("source") or self.source,
                "notes": notes[:2000] or None,
            }
            daily_rows.append(row)

        hourly_rows = [
            {
                "machine": machine,
                "cut_type": cut_type,
                "source": self.source,
                **values,
            }
            for _, values in sorted(self.hourly.items())
        ]
        job_rows = [
            {
                "machine": machine,
                "cut_type": cut_type,
                "source": self.source,
                **values,
            }
            for _, values in sorted(self.jobs.items())
        ]
        event_rows = [
            {
                "machine": machine,
                "cut_type": cut_type,
                "source": self.source,
                **values,
            }
            for values in self.events
        ]
        return daily_rows, hourly_rows, job_rows, event_rows


def as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def calc_metrics(
    cut_s: int | None,
    on_s: int | None,
    stop_s: int | None,
    plan_min: int | None,
    good: float | None,
    bad: float | None,
) -> tuple[float | None, float | None, float | None, float | None]:
    availability = None
    if on_s is not None and plan_min:
        availability = min(on_s / (plan_min * 60), 1.0)
    elif on_s is not None and stop_s is not None and on_s + stop_s:
        availability = on_s / (on_s + stop_s)
    performance = min(cut_s / on_s, 1.0) if cut_s is not None and on_s else None
    quality = None
    if good is not None and bad is not None and good + bad:
        quality = good / (good + bad)
    oee = None
    if availability is not None and performance is not None and quality is not None:
        oee = availability * performance * quality
    return (
        round(availability, 6) if availability is not None else None,
        round(performance, 6) if performance is not None else None,
        round(quality, 6) if quality is not None else None,
        round(oee, 6) if oee is not None else None,
    )


def normalize_date(value: Any) -> str | None:
    if not value:
        return None
    text = str(value)[:10].replace("/", "-")
    match = DATE_RE.match(text)
    if not match:
        return None
    return f"{int(match.group(1)):04d}-{int(match.group(2)):02d}-{int(match.group(3)):02d}"


def read_text(path: Path, encoding: str = "utf-8") -> str:
    return path.read_bytes().decode(encoding, errors="replace")


def is_error(message: str) -> bool:
    lowered = message.lower()
    return any(pattern in lowered for pattern in ERROR_PATTERNS)


def classify_event(message: str) -> str:
    text = message.lower()
    if "停止加工" in message or "stop" in text:
        return "STOP"
    if "开始加工" in message or "加工" in message or "cut" in text:
        return "CUT"
    if "加载图形文件" in message or "load" in text:
        return "JOB_LOAD"
    if "关闭" in message or "close" in text:
        return "APP_CLOSE"
    return "INFO"


def parse_source(spec: dict[str, Any]) -> SourceResult:
    if spec["kind"] == "vamp":
        return parse_vamp(spec)
    if spec["kind"] == "detail":
        return parse_detail(spec)
    raise ValueError(f"unknown source kind: {spec['kind']}")


def parse_vamp(spec: dict[str, Any]) -> SourceResult:
    machine = spec["machine"]
    result = SourceResult(source=f"{machine}:vamp")

    oee_paths: list[Path] = []
    for rel in spec.get("oee_paths", []):
        path = DATA_ROOT / rel
        if path.exists():
            oee_paths.append(path)
    for pattern in spec.get("oee_globs", []):
        oee_paths.extend(sorted(DATA_ROOT.glob(pattern)))

    for path in oee_paths:
        try:
            payload = json.loads(read_text(path))
        except (json.JSONDecodeError, OSError):
            continue
        date = normalize_date(payload.get("Date"))
        if not date:
            continue
        cut_s = as_int(payload.get("CutTime"))
        on_s = as_int(payload.get("OnTime"))
        stop_s = max(on_s - cut_s, 0) if cut_s is not None and on_s is not None else None
        done = as_float(payload.get("AllDone"))
        result.add_daily(
            date,
            cut_s=cut_s,
            on_s=on_s,
            stop_s=stop_s,
            output_qty=done,
            good_qty=done,
            source=f"{machine}:oee",
        )
        for item in payload.get("DoneFileInfo", []):
            job_name = str(item.get("File") or item.get("Path") or "UNKNOWN")
            result.add_job(
                date,
                job_name,
                output_qty=as_float(item.get("Count")) or 0,
                source=f"{machine}:oee",
            )
        result.add_note(date, f"OEE source: {path.relative_to(DATA_ROOT)}")

    worklog_dir = Path(spec.get("worklog_dir") or DATA_ROOT / "NONE")
    if DATA_ROOT.is_absolute() and not worklog_dir.is_absolute():
        worklog_dir = DATA_ROOT / worklog_dir
    if worklog_dir.exists():
        dat_output: dict[str, float] = {}
        for path in sorted(worklog_dir.rglob("*.dat")):
            date = normalize_date(path.stem)
            if not date:
                continue
            for line in read_text(path).splitlines():
                fields = parse_tab_line(line)
                if not fields:
                    continue
                record_time = fields.get("RecordTime", "00:00:00")
                hour = hour_from_time(record_time)
                if hour is None:
                    continue
                count = as_float(fields.get("WorkCount")) or 0
                dat_output[date] = dat_output.get(date, 0) + count
                result.add_hourly(
                    date,
                    hour,
                    output_qty=count,
                    good_qty=count,
                    source=f"{machine}:worklog_dat",
                )
                job_name = fields.get("FileName") or "UNKNOWN"
                detail = fields.get("Detail", "")
                result.add_job(
                    date,
                    job_name,
                    output_qty=count,
                    detail=detail,
                    source=f"{machine}:worklog_dat",
                )
        for date, count in dat_output.items():
            if date not in result.daily:
                result.add_daily(
                    date,
                    output_qty=count,
                    good_qty=count,
                    source=f"{machine}:worklog_dat",
                )

        for path in sorted(worklog_dir.rglob("*.opr")):
            year = path.parent.name[:4]
            if not year.isdigit():
                year = str(datetime.fromtimestamp(path.stat().st_mtime).year)
            for line in read_text(path, "gb18030").splitlines():
                match = OPR_RE.match(line.strip())
                if not match:
                    continue
                month, day, hour, minute, second, message = match.groups()
                date = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
                event_time = f"{date} {int(hour):02d}:{int(minute):02d}:{int(second):02d}"
                result.add_event(
                    date,
                    event_time,
                    classify_event(message),
                    message.strip(),
                    "error" if is_error(message) else "info",
                    source=f"{machine}:worklog_opr",
                )

    app_log_rel = spec.get("app_log")
    if app_log_rel:
        app_log = DATA_ROOT / app_log_rel
        if app_log.exists():
            year = str(datetime.fromtimestamp(app_log.stat().st_mtime).year)
            for line in read_text(app_log, "gb18030").splitlines():
                match = APP_LOG_RE.match(line.strip())
                if not match:
                    continue
                month, day, hour, minute, second, message = match.groups()
                date = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
                if not is_error(message):
                    continue
                event_time = f"{date} {int(hour):02d}:{int(minute):02d}:{int(second):02d}"
                result.add_event(
                    date,
                    event_time,
                    "ERROR",
                    message.strip(),
                    "error",
                    source=f"{machine}:app_log",
                )

    aose_rel = spec.get("aose_dir")
    if aose_rel:
        aose_dir = DATA_ROOT / aose_rel
        aose_hours: dict[tuple[str, int], dict[str, float]] = {}
        production_file = aose_dir / "Date" / "ProductionRecords.json"
        if production_file.exists():
            try:
                records = json.loads(read_text(production_file))
            except json.JSONDecodeError:
                records = []
            for item in records:
                date = normalize_date(item.get("Date"))
                hour = as_int(item.get("Hour"))
                if not date or hour is None or not 0 <= hour <= 23:
                    continue
                count = as_float(item.get("ProductionCount")) or 0
                aose_hours.setdefault((date, hour), {"output_qty": count, "good_qty": count})

        info_file = aose_dir / "数据汇总" / "ProductInfos.txt"
        if info_file.exists():
            try:
                infos = json.loads(read_text(info_file))
            except json.JSONDecodeError:
                infos = []
            for item in infos:
                date = normalize_date(item.get("Date"))
                if not date:
                    continue
                for key, value in item.items():
                    match = re.fullmatch(r"hour(\d+)", str(key))
                    if not match:
                        continue
                    hour = int(match.group(1))
                    good_text, _, total_text = str(value).partition("/")
                    aose_hours[(date, hour)] = {
                        "output_qty": as_float(total_text) or 0,
                        "good_qty": as_float(good_text) or 0,
                    }

        for (date, hour), values in aose_hours.items():
            result.add_hourly(date, hour, source=f"{machine}:aose", **values)
        for date in {key[0] for key in aose_hours}:
            if date in result.daily:
                continue
            hours = [value for (day, _), value in aose_hours.items() if day == date]
            output_qty = sum(float(item.get("output_qty") or 0) for item in hours)
            good_qty = sum(float(item.get("good_qty") or 0) for item in hours)
            result.add_daily(
                date,
                output_qty=output_qty,
                good_qty=good_qty,
                source=f"{machine}:aose",
            )
            result.add_note(date, "AoSe hourly production merged")

    return result


def parse_detail(spec: dict[str, Any]) -> SourceResult:
    machine = spec["machine"]
    result = SourceResult(source=f"{machine}:detail")

    machine_db = resolve(spec.get("machine_db"))
    if machine_db and machine_db.exists():
        parse_machine_db(machine_db, result)

    productivity_db = resolve(spec.get("productivity_db"))
    if productivity_db and productivity_db.exists():
        parse_productivity_db(productivity_db, machine, result)

    gbos_dir = resolve(spec.get("gbos_dir"))
    if gbos_dir and gbos_dir.exists():
        for date in list(result.daily):
            folder = gbos_dir / date.replace("-", "")
            count = len(list(folder.glob("*.plt"))) + len(list(folder.glob("*.GBOS"))) if folder.exists() else 0
            if folder.exists() and not count:
                count = len(list(folder.iterdir()))
            result.add_daily(date, gbos_files=count)

    log_dir = resolve(spec.get("log_dir"))
    if log_dir and log_dir.exists():
        for path in sorted(log_dir.glob("Log_*.ini")):
            date = normalize_date(path.stem.replace("Log_", ""))
            if not date:
                continue
            error_count = 0
            for line in read_text(path, "gb18030").splitlines():
                if not is_error(line):
                    continue
                error_count += 1
                if error_count <= 200:
                    result.add_event(
                        date,
                        "",
                        "ERROR",
                        line.strip(),
                        "error",
                        source=f"{machine}:trocut_log",
                    )
            if error_count:
                result.add_note(date, f"log_errors={error_count}")
                result.add_daily(date, notes=f"log_errors={error_count}")

    return result


def resolve(value: Any) -> Path | None:
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else DATA_ROOT / path


def parse_tab_line(line: str) -> dict[str, str]:
    parts = [part.strip() for part in line.split("\t")]
    if len(parts) < 2:
        return {}
    return {parts[i]: parts[i + 1] for i in range(0, len(parts) - 1, 2)}


def hour_from_time(value: str) -> int | None:
    parts = value.split(":")
    if not parts:
        return None
    try:
        hour = int(parts[0])
    except ValueError:
        return None
    return hour if 0 <= hour <= 23 else None


def read_rows(path: Path, query: str) -> list[sqlite3.Row]:
    with sqlite3.connect(str(path)) as con:
        con.row_factory = sqlite3.Row
        return list(con.execute(query))


def parse_machine_db(path: Path, result: SourceResult) -> None:
    for row in read_rows(path, "SELECT * FROM local_time ORDER BY id"):
        date = normalize_date(row["info_date"])
        if not date:
            continue
        result.add_daily(
            date,
            cut_s=(result.daily.get(date, {}).get("cut_s") or 0) + int(row["cut_time"] or 0),
            stop_s=(result.daily.get(date, {}).get("stop_s") or 0) + int(row["stop_time"] or 0),
            on_s=(result.daily.get(date, {}).get("on_s") or 0) + int(row["on_time"] or 0),
            plan_min=result.daily.get(date, {}).get("plan_min") or 1335,
            source="machine_db:local_time",
        )

    for row in read_rows(path, "SELECT * FROM cuttime_info ORDER BY id"):
        date = normalize_date(row["info_date"])
        if not date:
            continue
        result.add_event(
            date,
            str(row["startTime"] or ""),
            "CUT",
            f"passSeconds={row['passSeconds']}",
            source="machine_db:cuttime",
        )

    for row in read_rows(path, "SELECT * FROM stop_info ORDER BY id"):
        date = normalize_date(row["info_date"])
        if not date:
            continue
        result.add_event(
            date,
            str(row["startTime"] or ""),
            "STOP",
            f"nIndex={row['nIndex']} passSeconds={row['passSeconds']}",
            source="machine_db:stop",
        )

    for row in read_rows(path, "SELECT * FROM done_info ORDER BY id"):
        date = normalize_date(row["info_date"])
        if not date:
            continue
        count = as_float(row["done_cnt"]) or 0
        bad = as_float(row["done_badcnt"]) or 0
        result.add_daily(
            date,
            output_qty=(result.daily.get(date, {}).get("output_qty") or 0) + count,
            good_qty=(result.daily.get(date, {}).get("good_qty") or 0) + count,
            bad_qty=(result.daily.get(date, {}).get("bad_qty") or 0) + bad,
            source="machine_db:done_info",
        )
        job_name = f"{row['task_name'] or 'UNKNOWN'}/{row['part_no'] or ''}".rstrip("/")
        result.add_job(date, job_name, output_qty=count, source="machine_db:done_info")
        info_time = str(row["info_time"] or "")
        hour = hour_from_time(info_time.split(" ")[-1]) if info_time else None
        if hour is not None:
            result.add_hourly(
                date,
                hour,
                output_qty=count,
                good_qty=count,
                bad_qty=bad,
                source="machine_db:done_info",
            )

    for row in read_rows(path, "SELECT * FROM bad_info ORDER BY id"):
        date = normalize_date(row["info_date"])
        if not date:
            continue
        bad = as_float(row["bad_cnt"]) or 0
        result.add_daily(date, bad_qty=(result.daily.get(date, {}).get("bad_qty") or 0) + bad)


def parse_productivity_db(path: Path, machine: str, result: SourceResult) -> None:
    params = (machine,)
    rows = read_rows_with_params(path, "SELECT * FROM daily_summary WHERE machine = ? ORDER BY report_date", params)
    for row in rows:
        date = normalize_date(row["report_date"])
        if not date:
            continue
        availability = as_float(row["on_ratio"])
        if availability is not None and availability > 1:
            availability = availability / 100
        result.add_daily(
            date,
            cut_s=row["total_cut_s"],
            stop_s=row["total_stop_s"],
            on_s=row["total_on_s"],
            plan_min=row["plan_min"],
            output_qty=row["mesqty_sum"],
            good_qty=row["done_qty"],
            bad_qty=row["bad_qty"],
            gbos_files=row["gbos_files"],
            availability=availability,
            source=f"{machine}:productivity_daily",
        )
        result.add_note(date, row["source_note"] or "PROXY productivity summary")

    events = read_rows_with_params(
        path,
        "SELECT * FROM shift_events WHERE machine = ? ORDER BY event_time",
        params,
    )
    for row in events:
        date = normalize_date(row["shift_date"])
        if not date:
            continue
        result.add_event(
            date,
            str(row["event_time"] or ""),
            str(row["event_type"] or "INFO"),
            f"{row['detail'] or ''} pass_s={row['pass_s']}",
            source=f"{machine}:shift_events",
        )


def read_rows_with_params(path: Path, query: str, params: Iterable[Any]) -> list[sqlite3.Row]:
    with sqlite3.connect(str(path)) as con:
        con.row_factory = sqlite3.Row
        return list(con.execute(query, tuple(params)))
