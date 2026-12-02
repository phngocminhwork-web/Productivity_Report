from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from worklog_analysis.report import build_report_data, empty_report_data

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_DATA_ROOT = Path.cwd()
MACHINE_GROUPS = {"EM": "Cắt", "AM": "Auto Marking", "LP": "Laser Punching"}
AUTOMARKING_REPORT_PATHS = {
    "AM_01": BASE_DIR / "data" / "auto_marking_a01.json",
    "AM_02": BASE_DIR / "data" / "auto_marking_a02.json",
    "AM_03": BASE_DIR / "data" / "auto_marking_b03.json",
}
MACHINE_FOLDERS = {
    **{
        f"EM_{index:02d}": "20261127_EM06" if index == 6 else "20261127_EM07" if index == 7 else f"EM_{index:02d}"
        for index in range(1, 11)
    },
    **{
        "AM_01": "Auto_Marking _A01",
        "AM_02": "Auo_Marking _A02",
        "AM_03": "Auto_Marking_B03",
    },
    **{f"LP_{index:02d}": f"LP_{index:02d}" for index in range(1, 6)},
}


def machine_name(machine_id: str) -> str:
    prefix, number = machine_id.split("_")
    if prefix == "EM":
        return f"EM {number}"
    return f"{MACHINE_GROUPS[prefix]} {number}"


def normalize_machine(raw: str | None) -> str:
    token = (raw or "").strip().upper().replace("-", "_").replace(" ", "_")
    if token in MACHINE_FOLDERS:
        return token
    prefix = "".join(char for char in token if char.isalpha())
    digits = "".join(char for char in token if char.isdigit())
    if prefix in MACHINE_GROUPS and digits:
        candidate = f"{prefix}_{int(digits):02d}"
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


def load_automarking_report(machine_id: str) -> dict:
    return json.loads(AUTOMARKING_REPORT_PATHS[machine_id].read_text(encoding="utf-8"))


def create_app(data_root: Path | None = None) -> FastAPI:
    root = Path(data_root or os.environ.get("EM_DATA_ROOT", DEFAULT_DATA_ROOT)).resolve()
    app = FastAPI(title="Productivity Report", docs_url=None, redoc_url=None)
    app.state.data_root = root
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    def worklog_for(machine: str) -> tuple[Path, str]:
        folder_name = MACHINE_FOLDERS[machine]
        return root / folder_name / "WorkLog", folder_name

    @app.get("/")
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "data_root": str(root)}

    @app.get("/bao_cao_ca.csv")
    def shift_csv():
        csv_path = root / "bao_cao_ca.csv"
        if not csv_path.is_file():
            raise HTTPException(status_code=404, detail="Không tìm thấy bao_cao_ca.csv")
        return FileResponse(csv_path, media_type="text/csv; charset=utf-8", filename="bao_cao_ca.csv")

    @app.get("/api/machines")
    def machines():
        items = []
        connected = 0
        for machine_id, folder_name in MACHINE_FOLDERS.items():
            live = (root / folder_name / "WorkLog").is_dir()
            source = folder_name
            if machine_id in AUTOMARKING_REPORT_PATHS:
                live = AUTOMARKING_REPORT_PATHS[machine_id].is_file()
                source = f"{folder_name}/ErrLog"
            connected += int(live)
            items.append({
                "id": machine_id,
                "name": machine_name(machine_id),
                "source": source,
                "status": "live" if live else "empty",
                "group": MACHINE_GROUPS[machine_id.split("_")[0]],
                "process": "marking" if machine_id.split("_")[0] == "AM" else "cutting",
            })
        return {"items": items, "connected": connected}

    @app.get("/api/report")
    def report(machine: str = "EM_06", start: str | None = None, end: str | None = None, window: str | None = None):
        machine_id = normalize_machine(machine)
        start_date = parse_date(start, "Từ ngày")
        end_date = parse_date(end, "Đến ngày")
        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=400, detail="Từ ngày phải trước hoặc bằng Đến ngày")
        if window and window not in ("full", "two_shifts", "admin"):
            raise HTTPException(status_code=400, detail="Phạm vi không hợp lệ")
        worklog_dir, folder_name = worklog_for(machine_id)
        source = f"{folder_name}/ErrLog" if machine_id in AUTOMARKING_REPORT_PATHS else folder_name
        if machine_id in AUTOMARKING_REPORT_PATHS:
            payload = load_automarking_report(machine_id)
        elif worklog_dir.is_dir():
            try:
                payload = build_report_data(
                    worklog_dir,
                    machine=machine_id,
                    start_date=start if start_date else None,
                    end_date=end if end_date else None,
                    window=window,
                )
            except (FileNotFoundError, ValueError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        else:
            payload = empty_report_data(machine_id, window=window)
        payload["machine"].update({"name": machine_name(machine_id), "source": source})
        return payload

    return app


app = create_app()
