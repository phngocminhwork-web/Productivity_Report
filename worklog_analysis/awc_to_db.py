from __future__ import annotations

import argparse
import json
import os
import sqlite3
from bisect import bisect_left
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from .analyzer import (
    PAIR_THRESHOLD,
    Cycle,
    _decode,
    _hms,
    _with_pairs,
    machine_key,
    normalize_model,
    production_day,
)


def _text(value: object) -> str:
    if isinstance(value, bytes):
        return _decode(value).strip()
    return str(value or "").strip()


def _epoch(ts_text: str) -> float | None:
    try:
        return datetime.strptime(ts_text[:19], "%Y-%m-%d %H:%M:%S").timestamp()
    except ValueError:
        return None


def _connect_ro(path: Path) -> sqlite3.Connection:
    try:
        con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5.0)
    except sqlite3.OperationalError:
        con = sqlite3.connect(path, timeout=5.0)
    con.text_factory = bytes
    return con


def _tables(con: sqlite3.Connection) -> set[str]:
    return {
        _text(row[0])
        for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }


def _parse_ts(ts_str: str) -> tuple[str, str, str, int, float] | None:
    if len(ts_str) < 19:
        return None
    ts = _epoch(ts_str)
    if ts is None:
        return None
    file_day = ts_str[:10]
    rec_time = ts_str[11:19]
    rec_sec = _hms(rec_time)
    if rec_sec is None:
        return None
    return production_day(file_day, rec_sec), file_day, rec_time, rec_sec, ts


def _extract_awc_rows(src_path: Path, machine: str = "EM_02") -> list[dict]:
    """Parse raw AWC MachineInfo.db (done_info + cuttime_info) into normalized row dicts."""
    m_key = machine_key(machine)
    con = _connect_ro(src_path)
    try:
        tbls = _tables(con)
        cut_sessions: list[tuple[float, float, float, str]] = []
        if "cuttime_info" in tbls:
            for start_raw, pass_raw in con.execute(
                "SELECT startTime, passSeconds FROM cuttime_info ORDER BY id"
            ):
                start_str = _text(start_raw)
                start_ts = _epoch(start_str)
                pass_s = max(float(_text(pass_raw) or 0), 0.0)
                if start_ts is not None and pass_s > 0:
                    cut_sessions.append((start_ts, start_ts + pass_s, pass_s, start_str))
            cut_sessions.sort(key=lambda item: item[1])
        end_times = [item[1] for item in cut_sessions]

        raw_done = (
            con.execute(
                """
                SELECT part_name, size, layer, done_cnt, done_usedseconds, info_time
                FROM done_info
                ORDER BY info_time, id
                """
            ).fetchall()
            if "done_info" in tbls
            else []
        )
    finally:
        con.close()

    parsed: list[dict] = []
    session_weights: dict[int, float] = defaultdict(float)
    seq_by_day: dict[str, int] = defaultdict(int)

    for part_raw, size_raw, layer_raw, cnt_raw, used_raw, time_raw in raw_done:
        ts_str = _text(time_raw)
        ts_info = _parse_ts(ts_str)
        if ts_info is None:
            continue
        day, file_day, rec_time, rec_sec, ts = ts_info

        model_raw = _text(part_raw)
        model = normalize_model(model_raw)
        size = _text(size_raw)
        layer = max(int(float(_text(layer_raw) or 1)), 1)
        done_cnt = max(int(float(_text(cnt_raw) or 0)), 0)
        pieces = done_cnt * layer
        used_s = max(float(_text(used_raw) or 0), 0.0)

        # Match done_info timestamp to the enclosing cuttime_info session [start-5s, end+5s]
        matched_idx: int | None = None
        if cut_sessions:
            pos = bisect_left(end_times, ts - 5)
            for idx in range(max(0, pos - 1), min(len(cut_sessions), pos + 3)):
                s_start, s_end, _, _ = cut_sessions[idx]
                if s_start - 5 <= ts <= s_end + 5:
                    matched_idx = idx
                    break
        if matched_idx is not None:
            session_weights[matched_idx] += max(done_cnt, 1)

        seq_by_day[file_day] += 1
        part_label = f"{model} ({size})" if size else model
        parsed.append(
            {
                "machine": m_key,
                "day": day,
                "file_day": file_day,
                "seq": seq_by_day[file_day],
                "record_time": rec_time,
                "record_second": rec_sec,
                "model_raw": model_raw,
                "model": model,
                "mode": f"AWC-L{layer}",
                "pieces": pieces,
                "done_cnt": done_cnt,
                "used_s": used_s,
                "matched_idx": matched_idx,
                "feed_mm": 0.0,
                "parts": [[part_label, pieces]],
                "parts_json": json.dumps([[part_label, pieces]], ensure_ascii=False),
            }
        )

    for row in parsed:
        idx = row["matched_idx"]
        if idx is not None:
            pass_s = cut_sessions[idx][2]
            weight = max(row["done_cnt"], 1)
            row["cut_s"] = round(pass_s * (weight / session_weights[idx]), 2)
        else:
            # done_usedseconds records per-cut seconds (~3s); scale by done_cnt when cuttime_info stops syncing
            row["cut_s"] = round(row["used_s"] * max(row["done_cnt"], 1), 2)

    for idx, (_, _, pass_s, start_str) in enumerate(cut_sessions):
        if idx in session_weights:
            continue
        ts_info = _parse_ts(start_str)
        if ts_info is None:
            continue
        day, file_day, rec_time, rec_sec, _ = ts_info
        seq_by_day[file_day] += 1
        parsed.append(
            {
                "machine": m_key,
                "day": day,
                "file_day": file_day,
                "seq": seq_by_day[file_day],
                "record_time": rec_time,
                "record_second": rec_sec,
                "model_raw": "",
                "model": "Unnamed",
                "mode": "AWC-CUT",
                "pieces": 0,
                "done_cnt": 0,
                "used_s": 0.0,
                "matched_idx": idx,
                "cut_s": round(pass_s, 2),
                "feed_mm": 0.0,
                "parts": [],
                "parts_json": "[]",
            }
        )
    parsed.sort(key=lambda item: item["record_time"])
    return parsed


def load_awc_cycles(src_path: Path, threshold: int = PAIR_THRESHOLD, machine: str = "EM_02") -> list[Cycle]:
    """Load Cycle objects directly from raw AWC MachineInfo.db."""
    rows = _extract_awc_rows(src_path, machine=machine)
    cycles = [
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
            parts=tuple((str(p[0]), int(p[1])) for p in row["parts"]),
            flags=(),
        )
        for row in rows
    ]
    return _with_pairs(cycles, threshold)


def convert_awc_db(src_path: Path, out_path: Path, machine: str = "EM_02") -> int:
    """Convert AWC MachineInfo.db (done_info + cuttime_info) into a cycles SQLite DB."""
    rows_to_insert = [
        (
            row["machine"],
            row["day"],
            row["file_day"],
            row["seq"],
            row["record_time"],
            row["record_second"],
            row["model_raw"],
            row["model"],
            row["mode"],
            row["pieces"],
            row["cut_s"],
            row["feed_mm"],
            row["parts_json"],
            "[]",
            0.0,
        )
        for row in _extract_awc_rows(src_path, machine=machine)
    ]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".db.tmp")
    if tmp_path.exists():
        tmp_path.unlink()
    out_con = sqlite3.connect(tmp_path)
    try:
        with out_con:
            out_con.execute(
                """
                CREATE TABLE cycles (
                    machine TEXT, day TEXT, file_day TEXT, seq INTEGER,
                    record_time TEXT, record_second INTEGER,
                    model_raw TEXT, model TEXT, mode TEXT,
                    pieces INTEGER, cut_s REAL, feed_mm REAL,
                    parts TEXT, flags TEXT, pairs REAL
                )
                """
            )
            out_con.executemany(
                "INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                rows_to_insert,
            )
            out_con.execute(
                "CREATE INDEX idx_cycles_machine_day_seq ON cycles (machine, file_day, seq)"
            )
    finally:
        out_con.close()
    os.replace(tmp_path, out_path)
    return len(rows_to_insert)


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert AWC MachineInfo.db to cycles SQLite DB")
    parser.add_argument(
        "--src",
        default=r"M:\EM_02\AWCPrograms\MachineInfo.db",
        help="Path to MachineInfo.db",
    )
    parser.add_argument(
        "--out",
        default=r"M:\EM_02.db",
        help="Output .db path (e.g. EM_02.db)",
    )
    parser.add_argument("--machine", default="EM_02", help="Machine ID (default: EM_02)")
    args = parser.parse_args()
    count = convert_awc_db(Path(args.src), Path(args.out), machine=args.machine)
    print(f"Exported {count} cycles for {machine_key(args.machine)} -> {args.out}")


if __name__ == "__main__":
    main()
