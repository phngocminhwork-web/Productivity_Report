from __future__ import annotations

import gzip
import hmac
import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from worklog_analysis.report import build_report_data, empty_report_data

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
SNAPSHOT_DIR = BASE_DIR / "data" / "snapshots"
FRONTEND_OUT_DIR = BASE_DIR.parent / "productivity_frontend" / "out"
DEFAULT_DATA_ROOT = Path.cwd()
MACHINE_GROUPS = {"EM": "Cắt · EM", "AM": "Auto Marking", "LP": "Laser Punching", "ATOM": "Cắt · ATOM"}
AUTOMARKING_REPORT_PATHS = {
    "AM_01": BASE_DIR / "data" / "auto_marking_a01.json",
    "AM_02": BASE_DIR / "data" / "auto_marking_a02.json",
    "AM_03": BASE_DIR / "data" / "auto_marking_b03.json",
}
MARKING_DB_FILES = {"AM_01": "AutoMarking 01.db"}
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
    **{f"ATOM_{index:02d}": f"ATOM_{index:02d}" for index in range(1, 14)},
}


def machine_name(machine_id: str) -> str:
    prefix, number = machine_id.split("_")
    if prefix in ("EM", "ATOM"):
        return f"{prefix} {number}"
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
    totals = {name: {"days": set(), "cycles": 0, "pieces": 0, "pairs": 0.0, "cut_h": 0.0} for name, _ in defs}
    by_day: dict[str, list[dict]] = {}
    for day, hours in sorted(daily_hours.items()):
        day_rows = {name: {"shift": name, "cycles": 0, "pieces": 0, "pairs": 0.0, "cut_h": 0.0} for name, _ in defs}
        for row in hours:
            for name, pred in defs:
                if pred(row["hour"]):
                    totals[name]["days"].add(day)
                    totals[name]["cycles"] += row["cycles"]
                    totals[name]["pieces"] += row["pieces"]
                    totals[name]["pairs"] += float(row.get("pairs", 0.0) or 0.0)
                    totals[name]["cut_h"] += row["cut_h"]
                    day_rows[name]["cycles"] += row["cycles"]
                    day_rows[name]["pieces"] += row["pieces"]
                    day_rows[name]["pairs"] += float(row.get("pairs", 0.0) or 0.0)
                    day_rows[name]["cut_h"] += row["cut_h"]
                    break
        by_day[day] = [
            {**r, "pairs": round(r["pairs"], 1), "cut_h": round(r["cut_h"], 2)}
            for r in day_rows.values()
            if r["cycles"] > 0
        ]
    summary = []
    for name, _ in defs:
        t = totals[name]
        active = len(t["days"])
        pairs = round(t["pairs"], 1)
        summary.append({
            "shift": name,
            "active_days": active,
            "cycles": t["cycles"],
            "pieces": t["pieces"],
            "pairs": pairs,
            "cut_h": round(t["cut_h"], 1),
            "pcs_per_day": round(t["pieces"] / active, 1) if active else 0.0,
            "pairs_per_day": round(pairs / active, 1) if active else 0.0,
        })
    return summary, by_day


DEFAULT_FACTORY_SERVER_IP = "192.168.43.90"


def _server_ip() -> str:
    return os.environ.get("FACTORY_SERVER_IP", "").strip() or DEFAULT_FACTORY_SERVER_IP


WEEKDAYS = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")


def _connect_ro(db_path: Path) -> sqlite3.Connection:
    try:
        return sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True, timeout=2.0)
    except sqlite3.OperationalError:
        return sqlite3.connect(db_path, timeout=2.0)


def _load_automarking_from_db(machine_id: str, db_path: Path) -> dict:
    con = _connect_ro(db_path)
    try:
        daily_rows = con.execute(
            "SELECT report_date, cut_s, on_s, output_qty FROM fact_daily WHERE output_qty > 0 ORDER BY report_date"
        ).fetchall()
        hourly_rows = con.execute(
            "SELECT report_date, hour, output_qty FROM fact_hourly WHERE output_qty > 0 ORDER BY report_date, hour"
        ).fetchall()
    finally:
        con.close()

    hours_by_day: dict[str, list[tuple[int, float]]] = {}
    for day, hour, qty in hourly_rows:
        hours_by_day.setdefault(day, []).append((int(hour), float(qty)))

    daily = []
    daily_hours = {}
    for day, cut_s, on_s, output_qty in daily_rows:
        hours = hours_by_day.get(day, [])
        first_h = hours[0][0] if hours else 0
        last_h = hours[-1][0] if hours else 23
        pieces = int(round(output_qty))
        cut_s = cut_s or 0
        on_s = on_s or 0
        cut_h = round(cut_s / 3600, 2)
        window_h = round(on_s / 3600, 2)
        daily.append({
            "date": day,
            "weekday": WEEKDAYS[date.fromisoformat(day).weekday()],
            "first": f"{first_h:02d}:00:00",
            "last": f"{last_h:02d}:59:59",
            "cycles": pieces,
            "pieces": pieces,
            "pairs": 0.0,
            "cut_h": cut_h,
            "window_h": window_h,
            "cut_util_pct": round(cut_s / on_s * 100, 1) if on_s else 0.0,
            "pcs_per_cut_h": round(pieces / (cut_s / 3600), 1) if cut_s else None,
            "pairs_per_cut_h": 0.0,
            "idle_over_5min_h": round(max(on_s - cut_s, 0) / 3600, 2),
            "biggest_gap_min": 0.0,
        })
        day_qty = sum(q for _, q in hours) or output_qty or 1
        daily_hours[day] = [
            {
                "hour": h,
                "cycles": int(round(q)),
                "pieces": int(round(q)),
                "pairs": 0.0,
                "cut_h": round(cut_h * (q / day_qty), 2),
                "first": f"{h:02d}:00:00",
                "last": f"{h:02d}:59:59",
                "models": [{"model": "Mark", "cycles": int(round(q)), "pieces": int(round(q))}],
            }
            for h, q in hours
        ]

    payload = empty_report_data(machine_id)
    payload["machine"].update({"group": "Auto Marking", "status": "live", "process": "marking"})
    payload["kpis"].update({
        "cycles": sum(r["cycles"] for r in daily),
        "pieces": sum(r["pieces"] for r in daily),
        "cut_hours": round(sum(r["cut_h"] for r in daily), 1),
        "window_hours": round(sum(r["window_h"] for r in daily), 1),
        "idle_hours": round(sum(max(r["window_h"] - r["cut_h"], 0) for r in daily), 1),
        "distinct_models": 1 if daily else 0,
    })
    payload["daily"] = daily
    payload["daily_hours"] = daily_hours
    json_path = AUTOMARKING_REPORT_PATHS.get(machine_id)
    if json_path and json_path.is_file():
        cached = json.loads(json_path.read_text(encoding="utf-8"))
        payload["gaps_by_day"] = cached.get("gaps_by_day", {})
    return payload


def _filter_report_payload(
    payload: dict,
    machine_id: str,
    start_date=None,
    end_date=None,
    window: str | None = None,
) -> dict:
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
            pairs = round(sum(float(h.get("pairs", 0.0) or 0.0) for h in hrs), 1)
            cut_h = round(sum(h["cut_h"] for h in hrs), 2)
            win_h = min(row.get("window_h", 9.0) or 9.0, 9.0)
            row = {
                **row,
                "first": hrs[0]["first"],
                "last": hrs[-1]["last"],
                "cycles": cycles,
                "pieces": pieces,
                "pairs": pairs,
                "cut_h": cut_h,
                "window_h": round(win_h, 2),
                "cut_util_pct": round(cut_h / win_h * 100, 1) if win_h else 0.0,
                "pcs_per_cut_h": round(pieces / cut_h, 1) if cut_h else 0.0,
                "pairs_per_cut_h": round(pairs / cut_h, 1) if cut_h else 0.0,
            }
        if hrs:
            daily_hours[day] = hrs
        daily.append(row)

    if not daily:
        return empty_report_data(machine_id, window=win)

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
    total_pairs = round(sum(float(r.get("pairs", 0.0) or 0.0) for r in daily), 1)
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
        w["pairs"] += float(r.get("pairs", 0.0) or 0.0)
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

    out = dict(payload)
    out["period"] = {
        "start": start_s or daily[0]["date"],
        "end": end_s or daily[-1]["date"],
        "first_day": daily[0]["date"],
        "last_day": daily[-1]["date"],
        "calendar_days": cal_days,
        "active_days": len(daily),
        "missing_days": missing,
        "window": win,
    }
    out["kpis"] = {
        **payload.get("kpis", {}),
        "cycles": total_cycles,
        "pieces": total_pieces,
        "pairs": total_pairs,
        "cut_hours": total_cut_h,
        "window_hours": total_win_h,
        "idle_hours": idle_h,
        "cut_util_pct": round(total_cut_h / total_win_h * 100, 1) if total_win_h else 0.0,
        "pieces_per_cut_hour": round(total_pieces / total_cut_h, 1) if total_cut_h else 0.0,
        "pairs_per_cut_hour": round(total_pairs / total_cut_h, 1) if total_cut_h else 0.0,
        "pieces_per_active_day": round(total_pieces / len(daily), 1) if daily else 0.0,
        "pairs_per_active_day": round(total_pairs / len(daily), 1) if daily else 0.0,
    }
    out["daily"] = daily
    out["daily_hours"] = daily_hours
    if payload.get("machine", {}).get("process") == "marking":
        out["models"] = [
            {"model": "UNNAMED", "cycles": total_cycles, "pieces": total_pieces, "pairs": 0.0, "share_pct": 100.0, "cut_h": total_cut_h}
        ]
    out["weekly"] = [
        {
            **w,
            "pairs": round(w["pairs"], 1),
            "cut_h": round(w["cut_h"], 1),
            "pairs_per_cut_h": round(w["pairs"] / w["cut_h"], 1) if w["cut_h"] else 0.0,
        }
        for w in weekly_map.values()
    ]
    out["shifts"] = shifts
    out["shifts_3"] = shifts_3
    out["daily_shifts"] = daily_shifts
    out["daily_shifts_3"] = daily_shifts_3
    out["gaps_by_day"] = gaps_by_day
    out["top_gaps"] = top_gaps
    return out


def load_automarking_report(
    machine_id: str,
    start_date=None,
    end_date=None,
    window: str | None = None,
    db_path: Path | None = None,
) -> dict:
    if db_path is not None:
        payload = _load_automarking_from_db(machine_id, db_path)
    else:
        payload = json.loads(AUTOMARKING_REPORT_PATHS[machine_id].read_text(encoding="utf-8"))
    return _filter_report_payload(payload, machine_id, start_date=start_date, end_date=end_date, window=window)


def _snapshot_machines(snapshot_dir: Path = SNAPSHOT_DIR) -> dict | None:
    path = snapshot_dir / "machines.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _load_snapshot_report(
    machine_id: str,
    start_date=None,
    end_date=None,
    window: str | None = None,
    snapshot_dir: Path = SNAPSHOT_DIR,
) -> dict | None:
    gz_path = snapshot_dir / f"{machine_id}.json.gz"
    if not gz_path.is_file():
        return None
    with gzip.open(gz_path, "rt", encoding="utf-8") as fh:
        payload = json.load(fh)
    return _filter_report_payload(payload, machine_id, start_date=start_date, end_date=end_date, window=window)


def _has_table(db_path: Path, table_name: str = "cycles") -> bool:
    con = _connect_ro(db_path)
    try:
        row = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
        ).fetchone()
        return row is not None
    except sqlite3.DatabaseError:
        return False
    finally:
        con.close()


def _find_db(root: Path, machine_id: str, prefer_component: bool = True) -> Path | None:
    names = (f"{machine_id}_Component.db", f"{machine_id}.db", f"{machine_id.replace('_', '')}.db")
    # Vamp: EM_06/EM_07 có cả 2 file, phải bỏ hẳn bản _Component.
    for name in names if prefer_component else names[1:]:
        candidate = root / name
        if candidate.is_file() and (_has_table(candidate, "cycles") or _has_table(candidate, "done_info")):
            return candidate
    return None


def _find_marking_db(root: Path, machine_id: str) -> Path | None:
    for name in (MARKING_DB_FILES.get(machine_id, f"{machine_name(machine_id)}.db"), f"{machine_id}.db", f"{machine_id.replace('_', '')}.db"):
        candidate = root / name
        if candidate.is_file() and _has_table(candidate, "fact_daily"):
            return candidate
    return None


def _latest_synced_at(root: Path, snapshot_dir: Path = SNAPSHOT_DIR, prefer_snapshot: bool = False) -> str | None:
    snap_machines = _snapshot_machines(snapshot_dir)
    if prefer_snapshot and snap_machines and snap_machines.get("synced_at"):
        return snap_machines["synced_at"]
    mtimes: list[float] = []
    for machine_id in MACHINE_FOLDERS:
        db_path = _find_db(root, machine_id) or _find_marking_db(root, machine_id)
        if db_path:
            mtimes.append(db_path.stat().st_mtime)
    if not mtimes and snap_machines and snap_machines.get("synced_at"):
        return snap_machines["synced_at"]
    for path in AUTOMARKING_REPORT_PATHS.values():
        if path.is_file():
            mtimes.append(path.stat().st_mtime)
    if not mtimes:
        return None
    return datetime.fromtimestamp(max(mtimes), tz=timezone.utc).astimezone().isoformat(timespec="seconds")


LIVE_API_CACHE_CONTROL = "public, max-age=0, s-maxage=30, stale-while-revalidate=30"


class _ImmutableStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def create_app(data_root: Path | None = None, snapshot_dir: Path | None = None) -> FastAPI:
    root = Path(data_root or os.environ.get("EM_DATA_ROOT", DEFAULT_DATA_ROOT)).resolve()
    snap_dir = snapshot_dir or (SNAPSHOT_DIR if data_root is None else root / "snapshots")
    fallback_root = BASE_DIR.parent if data_root is None and BASE_DIR.parent != root else None
    factory_url = os.environ.get("FACTORY_API_URL", "").strip().rstrip("/")
    factory_key = os.environ.get("FACTORY_API_KEY", "").strip()
    factory_timeout = float(os.environ.get("FACTORY_API_TIMEOUT", "4"))
    offline_cooldown = float(os.environ.get("FACTORY_OFFLINE_COOLDOWN", "15"))
    offline_until = 0.0
    kv_offline_until = 0.0
    cache_ttl = 30.0
    kv_ttl = 60.0
    cache_lock = threading.Lock()
    machines_cache: tuple[float, dict] | None = None
    synced_cache: tuple[float, str | None] | None = None
    report_cache: dict[tuple[str, str, str, str], tuple[float, Path | None, int, dict]] = {}
    proxy_machines_cache: tuple[float, bytes] | None = None
    proxy_csv_cache: tuple[float, bytes] | None = None
    proxy_report_cache: dict[tuple[str, str, str, str, str], tuple[float, bytes]] = {}
    kv_cache: dict[str, tuple[float, bytes]] = {}
    app = FastAPI(title="Productivity Report", docs_url=None, redoc_url=None)
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=4)
    app.state.data_root = root
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    has_next_frontend = (FRONTEND_OUT_DIR / "index.html").is_file()
    if has_next_frontend and (FRONTEND_OUT_DIR / "_next").is_dir():
        app.mount("/_next", _ImmutableStaticFiles(directory=FRONTEND_OUT_DIR / "_next"), name="next_assets")

    def cached_synced_at(prefer_snapshot: bool = False) -> str | None:
        nonlocal synced_cache
        now = time.monotonic()
        with cache_lock:
            if synced_cache and now < synced_cache[0]:
                return synced_cache[1]
        val = _latest_synced_at(root, snap_dir, prefer_snapshot=prefer_snapshot)
        with cache_lock:
            synced_cache = (time.monotonic() + cache_ttl, val)
        return val

    def worklog_for(machine: str) -> tuple[Path, str]:
        folder_name = MACHINE_FOLDERS[machine]
        candidate = root / folder_name / "WorkLog"
        if not candidate.is_dir() and fallback_root is not None:
            alt = fallback_root / folder_name / "WorkLog"
            if alt.is_dir():
                return alt, folder_name
        return candidate, folder_name

    def resolve_db(machine_id: str, prefer_component: bool = True) -> Path | None:
        return _find_db(root, machine_id, prefer_component) or (
            _find_db(fallback_root, machine_id, prefer_component) if fallback_root else None
        )

    def resolve_marking_db(machine_id: str) -> Path | None:
        return _find_marking_db(root, machine_id) or (_find_marking_db(fallback_root, machine_id) if fallback_root else None)

    def require_api_key(request: Request) -> None:
        if factory_url or not factory_key:
            return
        provided = request.headers.get("x-api-key", "")
        if not hmac.compare_digest(provided, factory_key):
            raise HTTPException(status_code=401, detail="Unauthorized")

    def _json_response(raw: bytes, cache_control: str = LIVE_API_CACHE_CONTROL) -> Response:
        return Response(content=raw, media_type="application/json", headers={"Cache-Control": cache_control})

    def proxy_get(path: str, params: dict[str, str] | None = None, timeout: float | None = None) -> bytes:
        nonlocal offline_until
        if time.monotonic() < offline_until:
            raise urllib.error.URLError("factory offline cooldown")
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        req = urllib.request.Request(
            f"{factory_url}{path}{query}",
            headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"},
        )
        if factory_key:
            req.add_header("X-API-Key", factory_key)
        try:
            with urllib.request.urlopen(req, timeout=timeout or factory_timeout) as resp:
                data = resp.read()
                encoding = (getattr(resp, "headers", None) or {}).get("Content-Encoding", "")
            if "gzip" in encoding.lower() or data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            offline_until = 0.0
            return data
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                offline_until = time.monotonic() + offline_cooldown
            raise
        except (urllib.error.URLError, TimeoutError, OSError):
            offline_until = time.monotonic() + offline_cooldown
            raise

    def kv_get(key: str) -> bytes | None:
        nonlocal kv_offline_until
        if not factory_url or not factory_key or time.monotonic() < kv_offline_until:
            return None
        now = time.monotonic()
        cached = kv_cache.get(key)
        if cached and now < cached[0]:
            return cached[1]
        req = urllib.request.Request(
            f"{factory_url}/snapshot/{key}",
            headers={"User-Agent": "Mozilla/5.0", "X-API-Key": factory_key},
        )
        try:
            with urllib.request.urlopen(req, timeout=min(factory_timeout, 3.0)) as resp:
                data = resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                kv_offline_until = time.monotonic() + offline_cooldown
            return None
        except (urllib.error.URLError, TimeoutError, OSError):
            kv_offline_until = time.monotonic() + offline_cooldown
            return None
        kv_cache[key] = (now + kv_ttl, data)
        return data

    @app.get("/")
    def index():
        target = FRONTEND_OUT_DIR / "index.html" if has_next_frontend else STATIC_DIR / "index.html"
        return FileResponse(target, headers={"Cache-Control": "public, max-age=0, must-revalidate"})

    @app.get("/favicon.ico")
    def favicon():
        ico = FRONTEND_OUT_DIR / "favicon.ico"
        if ico.is_file():
            return FileResponse(ico)
        raise HTTPException(status_code=404)

    @app.get("/api/health")
    def health(response: Response):
        response.headers["Cache-Control"] = "no-store"
        if factory_url:
            try:
                remote = json.loads(proxy_get("/api/health", timeout=min(factory_timeout, 3.0)))
                return {
                    "status": "ok",
                    "mode": "proxy",
                    "factory_online": True,
                    "synced_at": remote.get("synced_at"),
                }
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
                kv_raw = kv_get("machines.json")
                if kv_raw:
                    try:
                        return {
                            "status": "ok",
                            "mode": "proxy",
                            "factory_online": False,
                            "snapshot_source": "kv",
                            "synced_at": json.loads(kv_raw).get("synced_at"),
                        }
                    except json.JSONDecodeError:
                        pass
                return {
                    "status": "ok",
                    "mode": "proxy",
                    "factory_online": False,
                    "synced_at": _latest_synced_at(root, snap_dir, prefer_snapshot=True),
                }
        return {"status": "ok", "mode": "local", "data_root": str(root), "synced_at": cached_synced_at()}

    @app.get("/bao_cao_ca.csv")
    def shift_csv(request: Request, response: Response):
        nonlocal proxy_csv_cache
        require_api_key(request)
        if factory_url:
            now = time.monotonic()
            with cache_lock:
                cached_csv = proxy_csv_cache
            if cached_csv and now < cached_csv[0]:
                return Response(
                    content=cached_csv[1],
                    media_type="text/csv; charset=utf-8",
                    headers={
                        "Content-Disposition": 'attachment; filename="bao_cao_ca.csv"',
                        "Cache-Control": LIVE_API_CACHE_CONTROL,
                    },
                )
            try:
                raw = proxy_get("/bao_cao_ca.csv")
                with cache_lock:
                    proxy_csv_cache = (time.monotonic() + cache_ttl, raw)
                return Response(
                    content=raw,
                    media_type="text/csv; charset=utf-8",
                    headers={
                        "Content-Disposition": 'attachment; filename="bao_cao_ca.csv"',
                        "Cache-Control": LIVE_API_CACHE_CONTROL,
                    },
                )
            except (urllib.error.URLError, TimeoutError, OSError):
                pass
            kv_raw = kv_get("bao_cao_ca.csv")
            if kv_raw:
                return Response(
                    content=kv_raw,
                    media_type="text/csv; charset=utf-8",
                    headers={
                        "Content-Disposition": 'attachment; filename="bao_cao_ca.csv"',
                        "Cache-Control": "no-store",
                    },
                )
        csv_path = root / "bao_cao_ca.csv"
        if not csv_path.is_file() and fallback_root is not None:
            csv_path = fallback_root / "bao_cao_ca.csv"
        if not csv_path.is_file():
            raise HTTPException(status_code=404, detail="Không tìm thấy bao_cao_ca.csv")
        response.headers["Cache-Control"] = "no-store" if factory_url else LIVE_API_CACHE_CONTROL
        return FileResponse(
            csv_path,
            media_type="text/csv; charset=utf-8",
            filename="bao_cao_ca.csv",
            headers={"Cache-Control": "no-store" if factory_url else LIVE_API_CACHE_CONTROL},
        )

    @app.get("/api/machines")
    def machines(request: Request, response: Response):
        nonlocal machines_cache, proxy_machines_cache
        require_api_key(request)
        if factory_url:
            now = time.monotonic()
            with cache_lock:
                cached_machines = proxy_machines_cache
            if cached_machines and now < cached_machines[0]:
                return _json_response(cached_machines[1])
            try:
                raw = proxy_get("/api/machines")
                json.loads(raw)
                with cache_lock:
                    proxy_machines_cache = (time.monotonic() + cache_ttl, raw)
                return _json_response(raw)
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
                response.headers["Cache-Control"] = "no-store"
                kv_raw = kv_get("machines.json")
                if kv_raw:
                    try:
                        snap = json.loads(kv_raw)
                    except json.JSONDecodeError:
                        snap = None
                    if snap and "items" in snap:
                        return {**snap, "factory_offline": True}
                snap = _snapshot_machines(snap_dir)
                if snap and "items" in snap:
                    return {**snap, "factory_offline": True}
        now = time.monotonic()
        with cache_lock:
            if machines_cache and now < machines_cache[0]:
                response.headers["Cache-Control"] = "no-store" if factory_url else LIVE_API_CACHE_CONTROL
                return machines_cache[1]
        items = []
        connected = 0
        for machine_id, folder_name in MACHINE_FOLDERS.items():
            worklog_dir, _ = worklog_for(machine_id)
            live = worklog_dir.is_dir() or resolve_db(machine_id) is not None
            source = folder_name
            if machine_id in AUTOMARKING_REPORT_PATHS:
                live = resolve_marking_db(machine_id) is not None or AUTOMARKING_REPORT_PATHS[machine_id].is_file()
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
        result = {"items": items, "connected": connected}
        if factory_url:
            result["factory_offline"] = True
            response.headers["Cache-Control"] = "no-store"
        else:
            response.headers["Cache-Control"] = LIVE_API_CACHE_CONTROL
        with cache_lock:
            machines_cache = (time.monotonic() + cache_ttl, result)
        return result

    @app.get("/api/report")
    def report(
        request: Request,
        response: Response,
        machine: str = "EM_06",
        start: str | None = None,
        end: str | None = None,
        window: str | None = None,
        source: str | None = None,
    ):
        require_api_key(request)
        machine_id = normalize_machine(machine)
        if source and source not in ("vamp", "component"):
            raise HTTPException(status_code=400, detail="Nguồn dữ liệu không hợp lệ")
        # EM_06/EM_07 cắt 2 loại: vamp (cycles) và chi tiết (*_Component.db, bảng done_info).
        # Không truyền source thì lấy theo file có thật (ưu tiên bản chi tiết như _find_db).
        if not source:
            resolved = resolve_db(machine_id)
            source = "component" if resolved and resolved.name.endswith("_Component.db") else "vamp"
        db_machine = f"{machine_id}_Component" if source == "component" else machine_id
        start_date = parse_date(start, "Từ ngày")
        end_date = parse_date(end, "Đến ngày")
        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=400, detail="Từ ngày phải trước hoặc bằng Đến ngày")
        if window and window not in ("full", "two_shifts", "admin"):
            raise HTTPException(status_code=400, detail="Phạm vi không hợp lệ")
        if factory_url:
            proxy_key = (machine_id, start or "", end or "", window or "", source or "")
            now = time.monotonic()
            with cache_lock:
                cached_proxy = proxy_report_cache.get(proxy_key)
            if cached_proxy and now < cached_proxy[0]:
                return _json_response(cached_proxy[1])
            params = {"machine": machine_id}
            if start:
                params["start"] = start
            if end:
                params["end"] = end
            if window:
                params["window"] = window
            if source:
                params["source"] = source
            try:
                payload = json.loads(proxy_get("/api/report", params=params))
                payload["server"] = _server_ip()
                encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                with cache_lock:
                    if len(proxy_report_cache) >= 64:
                        proxy_report_cache.clear()
                    proxy_report_cache[proxy_key] = (time.monotonic() + cache_ttl, encoded)
                return _json_response(encoded)
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
                pass
            response.headers["Cache-Control"] = "no-store"
            kv_raw = kv_get(f"{db_machine}.json.gz")
            if kv_raw:
                try:
                    payload = json.loads(gzip.decompress(kv_raw))
                    payload = _filter_report_payload(
                        payload, machine_id, start_date=start_date, end_date=end_date, window=window
                    )
                    payload["factory_offline"] = True
                    payload["snapshot_source"] = "kv"
                    payload["synced_at"] = payload.get("synced_at") or _latest_synced_at(
                        root, snap_dir, prefer_snapshot=True
                    )
                    payload["server"] = _server_ip()
                    return payload
                except (OSError, ValueError, json.JSONDecodeError):
                    pass
            snap_payload = _load_snapshot_report(
                db_machine,
                start_date=start_date,
                end_date=end_date,
                window=window,
                snapshot_dir=snap_dir,
            )
            if snap_payload is not None:
                snap_payload["factory_offline"] = True
                snap_payload["synced_at"] = snap_payload.get("synced_at") or _latest_synced_at(root, snap_dir, prefer_snapshot=True)
                snap_payload["server"] = _server_ip()
                return snap_payload

        cache_key = (db_machine, start or "", end or "", window or "")
        now = time.monotonic()
        with cache_lock:
            cached_entry = report_cache.get(cache_key)
        if cached_entry and now < cached_entry[0]:
            cached_path, cached_mtime, cached_payload = cached_entry[1], cached_entry[2], cached_entry[3]
            cur_mtime = cached_path.stat().st_mtime_ns if cached_path and cached_path.is_file() else 0
            if cur_mtime == cached_mtime:
                response.headers["Cache-Control"] = "no-store" if factory_url else LIVE_API_CACHE_CONTROL
                return cached_payload
        worklog_dir, folder_name = worklog_for(machine_id)
        source_label = f"{folder_name}/ErrLog" if machine_id in AUTOMARKING_REPORT_PATHS else folder_name
        if source == "component":
            source_label = f"{source_label} · cắt chi tiết"
        db_path = (
            resolve_marking_db(machine_id)
            if machine_id in AUTOMARKING_REPORT_PATHS
            else resolve_db(db_machine, prefer_component=source != "vamp")
        )
        mtime_ns = db_path.stat().st_mtime_ns if db_path and db_path.is_file() else 0
        if machine_id in AUTOMARKING_REPORT_PATHS:
            payload = load_automarking_report(
                machine_id,
                start_date=start_date,
                end_date=end_date,
                window=window,
                db_path=db_path,
            )
        elif worklog_dir.is_dir() or db_path is not None:
            try:
                payload = build_report_data(
                    worklog_dir,
                    machine=machine_id,
                    start_date=start if start_date else None,
                    end_date=end if end_date else None,
                    window=window,
                    db_path=db_path,
                )
            except (FileNotFoundError, ValueError) as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        else:
            payload = _load_snapshot_report(
                machine_id,
                start_date=start_date,
                end_date=end_date,
                window=window,
                snapshot_dir=snap_dir,
            ) or empty_report_data(machine_id, window=window)
        payload["machine"].update({"name": machine_name(machine_id), "source": source_label})
        if factory_url:
            payload["factory_offline"] = True
            response.headers["Cache-Control"] = "no-store"
        else:
            response.headers["Cache-Control"] = LIVE_API_CACHE_CONTROL
        payload["synced_at"] = cached_synced_at(prefer_snapshot=bool(factory_url))
        payload["server"] = _server_ip()
        with cache_lock:
            report_cache[cache_key] = (time.monotonic() + cache_ttl, db_path, mtime_ns, payload)
        return payload

    return app


app = create_app()
