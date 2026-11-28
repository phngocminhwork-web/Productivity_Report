from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, HTMLResponse, Response

from .analytics import fetch_daily, fetch_events, fetch_hourly, fetch_jobs, health_stats, previous_range
from .db import init_db
from .ingest import run_ingest
from .machines import fetch_machines
from .reports import render_dashboard, render_html_report, write_excel_export
from .schemas import (
    DailyRecord,
    EventRecord,
    HealthResponse,
    HourlyRecord,
    IngestResponse,
    JobRecord,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="EM Productivity API", version="0.1.0", lifespan=lifespan)

    @app.get("/oee", response_class=HTMLResponse)
    def oee_dashboard() -> FileResponse:
        path = Path(__file__).resolve().parent.parent / "oee_dashboard.html"
        return FileResponse(path, media_type="text/html; charset=utf-8")

    @app.get("/", response_class=HTMLResponse)
    def dashboard(
        start: str | None = None,
        end: str | None = None,
        cut_type: str = "all",
        machine: str = "all",
    ) -> HTMLResponse:
        daily = fetch_daily(start, end, cut_type, machine)
        hourly = fetch_hourly(start, end, cut_type, machine)
        jobs = fetch_jobs(start, end, cut_type, machine)
        events = fetch_events(start, end, cut_type, machine, limit=200)
        prev_start, prev_end = previous_range(start, end)
        previous_daily = (
            fetch_daily(prev_start, prev_end, cut_type, machine)
            if prev_start and prev_end
            else []
        )
        machine_rows = daily if machine == "all" else fetch_daily(start, end, cut_type, "all")
        filters = {"start": start or "", "end": end or "", "cut_type": cut_type, "machine": machine}
        return HTMLResponse(
            render_dashboard(
                daily,
                hourly,
                jobs,
                events,
                filters,
                previous_daily=previous_daily,
                machine_rows=machine_rows,
                health=health_stats(),
            )
        )

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        stats = health_stats()
        return HealthResponse(
            db_path=stats["db_path"],
            data_root=stats["data_root"],
            last_ingest=stats["last_ingest"],
            daily_rows=stats["daily_rows"],
            hourly_rows=stats["hourly_rows"],
            job_rows=stats["job_rows"],
            event_rows=stats["event_rows"],
        )

    @app.api_route("/api/ingest", methods=["GET", "POST"], response_model=IngestResponse)
    def ingest(machines: list[str] | None = Query(None)) -> IngestResponse:
        results = run_ingest(machines)
        return IngestResponse(results=results, total_rows=sum(item.rows_written for item in results))

    @app.get("/api/daily", response_model=list[DailyRecord])
    def daily(
        start: str | None = None,
        end: str | None = None,
        cut_type: str = "all",
        machine: str = "all",
    ) -> list[DailyRecord]:
        return [DailyRecord(**row) for row in fetch_daily(start, end, cut_type, machine)]

    @app.get("/api/machines")
    def machines() -> list[dict]:
        return fetch_machines()

    @app.get("/api/hourly", response_model=list[HourlyRecord])
    def hourly(
        start: str | None = None,
        end: str | None = None,
        cut_type: str = "all",
        machine: str = "all",
    ) -> list[HourlyRecord]:
        return [HourlyRecord(**row) for row in fetch_hourly(start, end, cut_type, machine)]

    @app.get("/api/jobs", response_model=list[JobRecord])
    def jobs(
        start: str | None = None,
        end: str | None = None,
        cut_type: str = "all",
        machine: str = "all",
    ) -> list[JobRecord]:
        return [JobRecord(**row) for row in fetch_jobs(start, end, cut_type, machine)]

    @app.get("/api/events", response_model=list[EventRecord])
    def events(
        start: str | None = None,
        end: str | None = None,
        cut_type: str = "all",
        machine: str = "all",
        severity: str = "all",
        limit: int = Query(500, ge=1, le=5000),
    ) -> list[EventRecord]:
        rows = fetch_events(start, end, cut_type, machine, severity, limit)
        return [EventRecord(**row) for row in rows]

    @app.get("/export/html")
    def export_html(
        start: str | None = None,
        end: str | None = None,
        cut_type: str = "all",
        machine: str = "all",
    ) -> Response:
        daily = fetch_daily(start, end, cut_type, machine)
        hourly = fetch_hourly(start, end, cut_type, machine)
        jobs = fetch_jobs(start, end, cut_type, machine)
        filters = {"start": start or "", "end": end or "", "cut_type": cut_type, "machine": machine}
        return Response(
            content=render_html_report(daily, hourly, jobs, filters),
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="productivity_report.html"'},
        )

    @app.get("/export/excel")
    def export_excel(
        start: str | None = None,
        end: str | None = None,
        cut_type: str = "all",
        machine: str = "all",
    ) -> FileResponse:
        daily = fetch_daily(start, end, cut_type, machine)
        hourly = fetch_hourly(start, end, cut_type, machine)
        jobs = fetch_jobs(start, end, cut_type, machine)
        events = fetch_events(start, end, cut_type, machine, limit=5000)
        path = write_excel_export(daily, hourly, jobs, events)
        return FileResponse(path, filename="productivity_report.xlsx")

    return app


app = create_app()
