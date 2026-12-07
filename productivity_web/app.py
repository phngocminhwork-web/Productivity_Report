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
FRONTEND_OUT_DIR = BASE_DIR.parent / "productivity_frontend" / "out"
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


def _agg_marking_shifts(daily_hours: dict, defs: list[tuple[str, object]]) -> tuple[list[dict], dict]:
    totals = {name: {"days": set(), "cycles": 0, "pieces": 0, "cut_h": 0.0} for name, _ in defs}
    by_day: dict[str, list[dict]] = {}
    for day, hours in sorted(daily_hours.items()):
        day_rows = {name: {"shift": name, "cycles": 0, "pieces": 0, "pairs": 0.0, "cut_h": 0.0} for name, _ in defs}
        for row in hours:
            for name, pred in defs:
                if pred(row["hour"]):
                    totals[name]["days"].add(day)
                    totals[name]["cycles"] += row["cycles"]
                    totals[name]["pieces"] += row["pieces"]
                    totals[name]["cut_h"] += row["cut_h"]
                    day_rows[name]["cycles"] += row["cycles"]
                    day_rows[name]["pieces"] += row["pieces"]
                    day_rows[name]["cut_h"] += row["cut_h"]
                    break
        by_day[day] = [{**r, "cut_h": round(r["cut_h"], 2)} for r in day_rows.values() if r["cycles"] > 0]
    summary = []
    for name, _ in defs:
        t = totals[name]
        active = len(t["days"])
        summary.append({
            "shift": name,
            "active_days": active,
            "cycles": t["cycles"],
            "pieces": t["pieces"],
            "pairs": 0.0,
            "cut_h": round(t["cut_h"], 1),
            "pcs_per_day": round(t["pieces"] / active, 1) if active else 0.0,
            "pairs_per_day": 0.0,
        })
    return summary, by_day


def load_automarking_report(
    machine_id: str,
    start_date=None,
    end_date=None,
    window: str | None = None,
) -> dict:
    payload = json.loads(AUTOMARKING_REPORT_PATHS[machine_id].read_text(encoding="utf-8"))
    win = window or "full"
    if not start_date and not end_date and win == "full":
        return payload

    start_s = start_date.isoformat() if start_date else None
    end_s = end_date.isoformat() if end_date else None
    raw_hours = payload.get("daily_hours", {})
    daily = []
    daily_hours = {}
    for row in payload.get("daily", []):
        day = row["date"]
        if (start_s and day < start_s) or (end_s and day > end_s):
            continue
        hrs = raw_hours.get(day, [])
        if win == "admin":
            hrs = [h for h in hrs if 7 <= h["hour"] <= 16]
            if not hrs:
                continue
            pieces = sum(h["pieces"] for h in hrs)
            cycles = sum(h["cycles"] for h in hrs)
            cut_h = round(sum(h["cut_h"] for h in hrs), 2)
            win_h = min(row.get("window_h", 9.0) or 9.0, 9.0)
            row = {
                **row,
                "first": hrs[0]["first"],
                "last": hrs[-1]["last"],
                "cycles": cycles,
                "pieces": pieces,
                "cut_h": cut_h,
                "window_h": round(win_h, 2),
                "cut_util_pct": round(cut_h / win_h * 100, 1) if win_h else 0.0,
                "pcs_per_cut_h": round(pieces / cut_h, 1) if cut_h else 0.0,
            }
        if hrs:
            daily_hours[day] = hrs
        daily.append(row)

    if not daily:
        return empty_report_data(machine_id, window=win)

    from datetime import timedelta

    first_d = datetime.strptime(daily[0]["date"], "%Y-%m-%d").date()
    last_d = datetime.strptime(daily[-1]["date"], "%Y-%m-%d").date()
    cal_days = (last_d - first_d).days + 1
    active_set = {r["date"] for r in daily}
    missing = [
        (first_d + timedelta(days=i)).isoformat()
        for i in range(cal_days)
        if (first_d + timedelta(days=i)).isoformat() not in active_set
    ]
    total_cycles = sum(r["cycles"] for r in daily)
    total_pieces = sum(r["pieces"] for r in daily)
    total_cut_h = round(sum(r["cut_h"] for r in daily), 1)
    total_win_h = round(sum(r["window_h"] for r in daily), 1)
    idle_h = round(max(total_win_h - total_cut_h, 0.0), 1)

    weekly_map: dict[str, dict] = {}
    for r in daily:
        iso = datetime.strptime(r["date"], "%Y-%m-%d").date().isocalendar()
        wk = f"{iso[0]}-W{iso[1]:02d}"
        w = weekly_map.setdefault(
            wk, {"week": wk, "active_days": 0, "pieces": 0, "pairs": 0.0, "cut_h": 0.0, "pairs_per_cut_h": 0.0}
        )
        w["active_days"] += 1
        w["pieces"] += r["pieces"]
        w["cut_h"] += r["cut_h"]

    gaps_by_day = {}
    for day, gaps in payload.get("gaps_by_day", {}).items():
        if day not in active_set:
            continue
        if win == "admin":
            gaps = [g for g in gaps if 7 <= int(g["start"][:2]) <= 16]
        if gaps:
            gaps_by_day[day] = gaps
    top_gaps = sorted((g for gs in gaps_by_day.values() for g in gs), key=lambda g: g["seconds"], reverse=True)[:30]

    shifts, daily_shifts = _agg_marking_shifts(
        daily_hours, [("Ngày 07:10-19:10", lambda h: 7 <= h < 19), ("Đêm 19:10-07:10", lambda h: h >= 19 or h < 7)]
    )
    shifts_3, daily_shifts_3 = _agg_marking_shifts(
        daily_hours,
        [
            ("Ca 1 06:00-14:00", lambda h: 6 <= h < 14),
            ("Ca 2 14:00-22:00", lambda h: 14 <= h < 22),
            ("Ca 3 22:00-06:00", lambda h: h >= 22 or h < 6),
        ],
    )

    payload["period"] = {
        "start": start_s or daily[0]["date"],
        "end": end_s or daily[-1]["date"],
        "first_day": daily[0]["date"],
        "last_day": daily[-1]["date"],
        "calendar_days": cal_days,
        "active_days": len(daily),
        "missing_days": missing,
        "window": win,
    }
    payload["kpis"].update({
        "cycles": total_cycles,
        "pieces": total_pieces,
        "cut_hours": total_cut_h,
        "window_hours": total_win_h,
        "idle_hours": idle_h,
        "cut_util_pct": round(total_cut_h / total_win_h * 100, 1) if total_win_h else 0.0,
        "pieces_per_cut_hour": round(total_pieces / total_cut_h, 1) if total_cut_h else 0.0,
        "pieces_per_active_day": round(total_pieces / len(daily), 1) if daily else 0.0,
    })
    payload["daily"] = daily
    payload["daily_hours"] = daily_hours
    payload["models"] = [
        {"model": "UNNAMED", "cycles": total_cycles, "pieces": total_pieces, "pairs": 0.0, "share_pct": 100.0, "cut_h": total_cut_h}
    ]
    payload["weekly"] = [{**w, "cut_h": round(w["cut_h"], 1)} for w in weekly_map.values()]
    payload["shifts"] = shifts
    payload["shifts_3"] = shifts_3
    payload["daily_shifts"] = daily_shifts
    payload["daily_shifts_3"] = daily_shifts_3
    payload["gaps_by_day"] = gaps_by_day
    payload["top_gaps"] = top_gaps
    return payload


def create_app(data_root: Path | None = None) -> FastAPI:
    root = Path(data_root or os.environ.get("EM_DATA_ROOT", DEFAULT_DATA_ROOT)).resolve()
    app = FastAPI(title="Productivity Report", docs_url=None, redoc_url=None)
    app.state.data_root = root
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    has_next_frontend = (FRONTEND_OUT_DIR / "index.html").is_file()
    if has_next_frontend and (FRONTEND_OUT_DIR / "_next").is_dir():
        app.mount("/_next", StaticFiles(directory=FRONTEND_OUT_DIR / "_next"), name="next_assets")

    def worklog_for(machine: str) -> tuple[Path, str]:
        folder_name = MACHINE_FOLDERS[machine]
        return root / folder_name / "WorkLog", folder_name

    @app.get("/")
    def index():
        if has_next_frontend:
            return FileResponse(FRONTEND_OUT_DIR / "index.html")
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/favicon.ico")
    def favicon():
        ico = FRONTEND_OUT_DIR / "favicon.ico"
        if ico.is_file():
            return FileResponse(ico)
        raise HTTPException(status_code=404)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "data_root": str(root)}

    @app.get("/bao_cao_ca.csv")
    def shift_csv():
        csv_path = root / "bao_cao_ca.csv"
        if not csv_path.is_file() and data_root is None:
            csv_path = BASE_DIR.parent / "bao_cao_ca.csv"
        if not csv_path.is_file():
            raise HTTPException(status_code=404, detail="Không tìm thấy bao_cao_ca.csv")
        return FileResponse(csv_path, media_type="text/csv; charset=utf-8", filename="bao_cao_ca.csv")

    @app.get("/api/machines")
    def machines():
        items = []
        connected = 0
        for machine_id, folder_name in MACHINE_FOLDERS.items():
            live = (root / folder_name / "WorkLog").is_dir() or (root / f"{machine_id}.db").is_file()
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
            payload = load_automarking_report(machine_id, start_date=start_date, end_date=end_date, window=window)
        elif worklog_dir.is_dir() or (root / f"{machine_id}.db").is_file():
            db_path = root / f"{machine_id}.db"
            try:
                payload = build_report_data(
                    worklog_dir,
                    machine=machine_id,
                    start_date=start if start_date else None,
                    end_date=end if end_date else None,
                    window=window,
                    db_path=db_path if db_path.is_file() else None,
                )
            except (FileNotFoundError, ValueError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        else:
            payload = empty_report_data(machine_id, window=window)
        payload["machine"].update({"name": machine_name(machine_id), "source": source})
        return payload

    return app


app = create_app()
