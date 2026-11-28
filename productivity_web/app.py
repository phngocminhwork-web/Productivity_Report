from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from worklog_analysis.report import build_report_data

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[1]
MACHINE_FOLDERS = {
    "EM_06": "20261127_EM06",
    "EM_07": "20261127_EM07",
}


def normalize_machine(raw: str | None) -> str:
    token = (raw or "").strip().upper().replace("-", "_").replace(" ", "_")
    if token in MACHINE_FOLDERS:
        return token
    digits = "".join(char for char in token if char.isdigit())
    if digits:
        candidate = f"EM_{int(digits):02d}"
        if candidate in MACHINE_FOLDERS:
            return candidate
    raise HTTPException(status_code=400, detail="Máy không hợp lệ")


def parse_date(value: str | None, label: str):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"{label} không đúng định dạng YYYY-MM-DD") from exc


def create_app(data_root: Path | None = None) -> FastAPI:
    root = Path(data_root or os.environ.get("EM_DATA_ROOT", DEFAULT_DATA_ROOT)).resolve()
    app = FastAPI(title="Productivity Report", docs_url=None, redoc_url=None)
    app.state.data_root = root
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    def worklog_for(machine: str) -> tuple[Path, str]:
        folder_name = MACHINE_FOLDERS[machine]
        folder = root / folder_name
        worklog_dir = folder / "WorkLog"
        if not worklog_dir.is_dir():
            raise HTTPException(status_code=400, detail=f"Không tìm thấy WorkLog cho {machine}")
        return worklog_dir, folder_name

    @app.get("/")
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "data_root": str(root)}

    @app.get("/api/machines")
    def machines():
        items = [
            {
                "id": machine_id,
                "name": machine_id.replace("_", " "),
                "source": folder_name,
                "status": "live",
            }
            for machine_id, folder_name in MACHINE_FOLDERS.items()
            if (root / folder_name / "WorkLog").is_dir()
        ]
        return {"items": items, "connected": len(items)}

    @app.get("/api/report")
    def report(machine: str = "EM_06", start: str | None = None, end: str | None = None):
        machine_id = normalize_machine(machine)
        start_date = parse_date(start, "Từ ngày")
        end_date = parse_date(end, "Đến ngày")
        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=400, detail="Từ ngày phải trước hoặc bằng Đến ngày")
        worklog_dir, folder_name = worklog_for(machine_id)
        try:
            payload = build_report_data(
                worklog_dir,
                machine=machine_id,
                start_date=start if start_date else None,
                end_date=end if end_date else None,
            )
        except (FileNotFoundError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        payload["machine"].update({"name": machine_id.replace("_", " "), "source": folder_name})
        return payload

    return app


app = create_app()
