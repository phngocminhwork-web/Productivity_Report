from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator

from .config import DB_PATH


@contextmanager
def connect(path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    con = sqlite3.connect(str(path or DB_PATH), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS fact_daily (
                machine TEXT NOT NULL,
                cut_type TEXT NOT NULL,
                report_date TEXT NOT NULL,
                cut_s INTEGER,
                stop_s INTEGER,
                on_s INTEGER,
                plan_min INTEGER,
                output_qty REAL,
                good_qty REAL,
                bad_qty REAL,
                gbos_files INTEGER,
                availability REAL,
                performance REAL,
                quality REAL,
                oee REAL,
                source TEXT,
                notes TEXT,
                PRIMARY KEY (machine, report_date)
            );

            CREATE TABLE IF NOT EXISTS fact_hourly (
                machine TEXT NOT NULL,
                cut_type TEXT NOT NULL,
                report_date TEXT NOT NULL,
                hour INTEGER NOT NULL,
                output_qty REAL,
                good_qty REAL,
                bad_qty REAL,
                source TEXT NOT NULL,
                PRIMARY KEY (machine, report_date, hour, source)
            );

            CREATE TABLE IF NOT EXISTS fact_job (
                machine TEXT NOT NULL,
                cut_type TEXT NOT NULL,
                report_date TEXT NOT NULL,
                job_name TEXT NOT NULL,
                output_qty REAL,
                detail TEXT,
                source TEXT NOT NULL,
                PRIMARY KEY (machine, report_date, job_name, source)
            );

            CREATE TABLE IF NOT EXISTS fact_event (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                machine TEXT NOT NULL,
                cut_type TEXT NOT NULL,
                report_date TEXT NOT NULL,
                event_time TEXT,
                event_type TEXT NOT NULL,
                message TEXT,
                source TEXT NOT NULL,
                severity TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ingest_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                rows_written INTEGER NOT NULL,
                status TEXT NOT NULL,
                message TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_daily_date ON fact_daily(report_date);
            CREATE INDEX IF NOT EXISTS idx_hourly_date ON fact_hourly(report_date);
            CREATE INDEX IF NOT EXISTS idx_job_date ON fact_job(report_date);
            CREATE INDEX IF NOT EXISTS idx_event_date ON fact_event(report_date);
            """
        )


def upsert_daily(con: sqlite3.Connection, rows: Iterable[dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    sql = """
        INSERT INTO fact_daily (
            machine, cut_type, report_date, cut_s, stop_s, on_s, plan_min,
            output_qty, good_qty, bad_qty, gbos_files, availability,
            performance, quality, oee, source, notes
        ) VALUES (
            :machine, :cut_type, :report_date, :cut_s, :stop_s, :on_s, :plan_min,
            :output_qty, :good_qty, :bad_qty, :gbos_files, :availability,
            :performance, :quality, :oee, :source, :notes
        )
        ON CONFLICT(machine, report_date) DO UPDATE SET
            cut_type = excluded.cut_type,
            cut_s = excluded.cut_s,
            stop_s = excluded.stop_s,
            on_s = excluded.on_s,
            plan_min = excluded.plan_min,
            output_qty = excluded.output_qty,
            good_qty = excluded.good_qty,
            bad_qty = excluded.bad_qty,
            gbos_files = excluded.gbos_files,
            availability = excluded.availability,
            performance = excluded.performance,
            quality = excluded.quality,
            oee = excluded.oee,
            source = excluded.source,
            notes = excluded.notes
    """
    con.executemany(sql, rows)
    return len(rows)


def replace_for_date(
    con: sqlite3.Connection,
    table: str,
    machine: str,
    report_date: str,
    rows: Iterable[dict[str, Any]],
) -> int:
    if table not in {"fact_hourly", "fact_job", "fact_event"}:
        raise ValueError(f"unsupported table: {table}")
    rows = list(rows)
    con.execute(f"DELETE FROM {table} WHERE machine = ? AND report_date = ?", (machine, report_date))
    if not rows:
        return 0
    columns = list(rows[0].keys())
    placeholders = ", ".join(f":{name}" for name in columns)
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    con.executemany(sql, rows)
    return len(rows)


def replace_all_for_machine(
    con: sqlite3.Connection,
    table: str,
    machine: str,
    rows: Iterable[dict[str, Any]],
) -> int:
    if table not in {"fact_hourly", "fact_job", "fact_event"}:
        raise ValueError(f"unsupported table: {table}")
    rows = list(rows)
    con.execute(f"DELETE FROM {table} WHERE machine = ?", (machine,))
    if not rows:
        return 0
    columns = list(rows[0].keys())
    placeholders = ", ".join(f":{name}" for name in columns)
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    con.executemany(sql, rows)
    return len(rows)


def log_ingest(
    con: sqlite3.Connection,
    source: str,
    started_at: str,
    finished_at: str,
    rows_written: int,
    status: str,
    message: str = "",
) -> None:
    con.execute(
        """INSERT INTO ingest_log
           (source, started_at, finished_at, rows_written, status, message)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (source, started_at, finished_at, rows_written, status, message[:2000]),
    )
