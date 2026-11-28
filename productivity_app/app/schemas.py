from __future__ import annotations

from pydantic import BaseModel


class DailyRecord(BaseModel):
    machine: str
    cut_type: str
    report_date: str
    cut_s: int | None = None
    stop_s: int | None = None
    on_s: int | None = None
    plan_min: int | None = None
    output_qty: float | None = None
    good_qty: float | None = None
    bad_qty: float | None = None
    gbos_files: int | None = None
    availability: float | None = None
    performance: float | None = None
    quality: float | None = None
    oee: float | None = None
    source: str | None = None
    notes: str | None = None
    benchmark_cycle_s: float | None = None
    setup_wait_s: float | None = None
    speed_loss_s: float | None = None
    setup_wait_pct: float | None = None
    speed_loss_pct: float | None = None
    data_quality_issue: bool | None = None


class HourlyRecord(BaseModel):
    machine: str
    cut_type: str
    report_date: str
    hour: int
    output_qty: float | None = None
    good_qty: float | None = None
    bad_qty: float | None = None
    source: str


class JobRecord(BaseModel):
    machine: str
    cut_type: str
    report_date: str
    job_name: str
    output_qty: float | None = None
    detail: str | None = None
    source: str


class EventRecord(BaseModel):
    id: int
    machine: str
    cut_type: str
    report_date: str
    event_time: str | None = None
    event_type: str
    message: str | None = None
    source: str
    severity: str


class IngestResult(BaseModel):
    source: str
    rows_written: int
    status: str
    message: str = ""


class IngestResponse(BaseModel):
    results: list[IngestResult]
    total_rows: int


class HealthResponse(BaseModel):
    db_path: str
    data_root: str
    last_ingest: dict | None = None
    daily_rows: int
    hourly_rows: int
    job_rows: int
    event_rows: int
