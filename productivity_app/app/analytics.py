from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any

from .db import connect


def previous_range(start: str | None, end: str | None) -> tuple[str | None, str | None]:
    if not start or not end:
        return None, None
    try:
        first = date.fromisoformat(start)
        last = date.fromisoformat(end)
    except ValueError:
        return None, None
    days = (last - first).days + 1
    if days < 1:
        return None, None
    return (first - timedelta(days=days)).isoformat(), (first - timedelta(days=1)).isoformat()


def _filters(
    start: str | None,
    end: str | None,
    cut_type: str | None,
    machine: str | None,
) -> tuple[list[str], list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if start:
        clauses.append("report_date >= ?")
        params.append(start)
    if end:
        clauses.append("report_date <= ?")
        params.append(end)
    if cut_type and cut_type != "all":
        clauses.append("cut_type = ?")
        params.append(cut_type)
    if machine and machine != "all":
        clauses.append("machine = ?")
        params.append(machine)
    return clauses, params


def _positive(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _is_negative(value: Any) -> bool:
    try:
        return float(value) < 0
    except (TypeError, ValueError):
        return False


def cycle_benchmarks(rows: list[dict[str, Any]]) -> dict[str, float]:
    cycles: dict[str, list[float]] = {}
    for row in rows:
        machine = row.get("machine")
        cut_s = _positive(row.get("cut_s"))
        output_qty = _positive(row.get("output_qty"))
        if not machine or cut_s is None or output_qty is None:
            continue
        cycle = cut_s / output_qty
        if cycle < 1.0:
            continue
        cycles.setdefault(machine, []).append(cycle)
    benchmarks: dict[str, float] = {}
    for machine, values in cycles.items():
        values.sort()
        index = math.ceil(len(values) * 0.1) - 1
        benchmarks[machine] = round(values[index], 3)
    return benchmarks


def split_performance_loss(
    rows: list[dict[str, Any]],
    benchmarks: dict[str, float],
) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        on_s = _positive(item.get("on_s"))
        cut_s = _positive(item.get("cut_s"))
        benchmark = _positive(benchmarks.get(item.get("machine")))
        item["benchmark_cycle_s"] = benchmark
        item["data_quality_issue"] = bool(
            _is_negative(item.get("on_s"))
            or _is_negative(item.get("cut_s"))
            or (on_s is None and cut_s is not None)
            or (on_s is not None and cut_s is not None and cut_s > on_s)
        )
        if on_s is None:
            item.update(
                setup_wait_s=None,
                speed_loss_s=None,
                setup_wait_pct=None,
                speed_loss_pct=None,
            )
            enriched.append(item)
            continue
        effective_cut_s = cut_s or 0.0
        setup_wait_s = max(0.0, on_s - effective_cut_s)
        output_qty = _positive(item.get("output_qty"))
        speed_loss_s = None
        if benchmark is not None and output_qty is not None:
            speed_loss_s = max(0.0, effective_cut_s - output_qty * benchmark)
        item["setup_wait_s"] = round(setup_wait_s, 1)
        item["speed_loss_s"] = round(speed_loss_s, 1) if speed_loss_s is not None else None
        item["setup_wait_pct"] = round(setup_wait_s / on_s * 100, 2)
        item["speed_loss_pct"] = round(speed_loss_s / on_s * 100, 2) if speed_loss_s is not None else None
        enriched.append(item)
    return enriched


def _daily_benchmarks() -> dict[str, float]:
    with connect() as con:
        rows = con.execute("SELECT machine, cut_s, output_qty FROM fact_daily").fetchall()
    return cycle_benchmarks([dict(row) for row in rows])


def fetch_daily(
    start: str | None = None,
    end: str | None = None,
    cut_type: str | None = None,
    machine: str | None = None,
) -> list[dict[str, Any]]:
    clauses, params = _filters(start, end, cut_type, machine)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as con:
        rows = con.execute(
            f"SELECT * FROM fact_daily {where} ORDER BY report_date DESC, machine",
            params,
        ).fetchall()
    return split_performance_loss([dict(row) for row in rows], _daily_benchmarks())


def fetch_hourly(
    start: str | None = None,
    end: str | None = None,
    cut_type: str | None = None,
    machine: str | None = None,
) -> list[dict[str, Any]]:
    clauses, params = _filters(start, end, cut_type, machine)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as con:
        rows = con.execute(
            f"SELECT * FROM fact_hourly {where} ORDER BY report_date DESC, machine, hour",
            params,
        ).fetchall()
    return [dict(row) for row in rows]


def fetch_jobs(
    start: str | None = None,
    end: str | None = None,
    cut_type: str | None = None,
    machine: str | None = None,
) -> list[dict[str, Any]]:
    clauses, params = _filters(start, end, cut_type, machine)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as con:
        rows = con.execute(
            f"SELECT * FROM fact_job {where} ORDER BY report_date DESC, machine, output_qty DESC",
            params,
        ).fetchall()
    return [dict(row) for row in rows]


def fetch_events(
    start: str | None = None,
    end: str | None = None,
    cut_type: str | None = None,
    machine: str | None = None,
    severity: str | None = None,
    limit: int = 500,
) -> list[dict[str, Any]]:
    clauses, params = _filters(start, end, cut_type, machine)
    if severity and severity != "all":
        clauses.append("severity = ?")
        params.append(severity)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as con:
        rows = con.execute(
            f"SELECT * FROM fact_event {where} ORDER BY report_date DESC, event_time DESC LIMIT ?",
            [*params, limit],
        ).fetchall()
    return [dict(row) for row in rows]


def health_stats() -> dict[str, Any]:
    from .config import DB_PATH, DATA_ROOT

    with connect() as con:
        counts = {}
        for table in ("fact_daily", "fact_hourly", "fact_job", "fact_event"):
            counts[table] = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        last = con.execute("SELECT * FROM ingest_log ORDER BY id DESC LIMIT 1").fetchone()
    return {
        "db_path": str(DB_PATH),
        "data_root": str(DATA_ROOT),
        "last_ingest": dict(last) if last else None,
        "daily_rows": counts["fact_daily"],
        "hourly_rows": counts["fact_hourly"],
        "job_rows": counts["fact_job"],
        "event_rows": counts["fact_event"],
    }
