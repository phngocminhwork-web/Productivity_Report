from __future__ import annotations

from datetime import datetime

from .config import MACHINES
from .db import connect, init_db, log_ingest, replace_all_for_machine, upsert_daily
from .schemas import IngestResult
from .sources import parse_source


def run_ingest(machines: list[str] | None = None) -> list[IngestResult]:
    init_db()
    results: list[IngestResult] = []
    requested = set(machines) if machines else None

    for spec in MACHINES:
        machine = spec["machine"]
        if requested and machine not in requested:
            continue
        started = datetime.now().isoformat(timespec="seconds")
        try:
            parsed = parse_source(spec)
            daily, hourly, jobs, events = parsed.materialize(spec)
            rows_written = len(daily) + len(hourly) + len(jobs) + len(events)
            with connect() as con:
                con.execute("DELETE FROM fact_daily WHERE machine = ?", (machine,))
                upsert_daily(con, daily)
                replace_all_for_machine(con, "fact_hourly", machine, hourly)
                replace_all_for_machine(con, "fact_job", machine, jobs)
                replace_all_for_machine(con, "fact_event", machine, events)
                log_ingest(
                    con,
                    parsed.source,
                    started,
                    datetime.now().isoformat(timespec="seconds"),
                    rows_written,
                    "ok",
                    f"daily={len(daily)} hourly={len(hourly)} jobs={len(jobs)} events={len(events)}",
                )
            results.append(
                IngestResult(
                    source=parsed.source,
                    rows_written=rows_written,
                    status="ok",
                    message=f"daily={len(daily)} hourly={len(hourly)} jobs={len(jobs)} events={len(events)}",
                )
            )
        except Exception as exc:
            with connect() as con:
                log_ingest(
                    con,
                    f"{machine}:vamp" if spec["kind"] == "vamp" else f"{machine}:detail",
                    started,
                    datetime.now().isoformat(timespec="seconds"),
                    0,
                    "error",
                    str(exc),
                )
            results.append(
                IngestResult(
                    source=machine,
                    rows_written=0,
                    status="error",
                    message=str(exc),
                )
            )
    return results
