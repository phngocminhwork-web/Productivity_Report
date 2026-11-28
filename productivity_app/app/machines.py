from __future__ import annotations

import configparser
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from .analytics import fetch_daily, fetch_events, fetch_jobs
from .config import DATA_ROOT, MACHINES


def _num(value: Any) -> float | None:
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


_DISPLAY_REPLACEMENTS = (
    (re.compile("停止加工"), "Stop"),
    (re.compile("开始加工"), "Start"),
    (re.compile("应用程序启动"), "Application started"),
    (re.compile("加载图形文件"), "Load drawing file"),
    (re.compile("关闭"), "Closed"),
    (re.compile("加工"), "Cutting"),
    (re.compile("失败"), "failed"),
    (re.compile("Không cập nhật"), "Not updated"),
    (re.compile("Chưa đặt tên"), "Unnamed"),
    (re.compile("Đang dừng"), "Stopped"),
    (re.compile("Đang chạy"), "Running"),
    (re.compile("Chờ việc"), "Idle"),
    (re.compile("Không có dữ liệu"), "No data"),
)


def _display_text(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    text = value
    for pattern, replacement in _DISPLAY_REPLACEMENTS:
        text = pattern.sub(replacement, text)
    return text


def _read_ini(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        parser.read_file(handle)
    return {section: dict(parser.items(section)) for section in parser.sections()}


def _sqlite_row(path: Path, sql: str) -> dict[str, Any] | None:
    if not path.exists():
        return None
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True, timeout=5) as con:
            con.row_factory = sqlite3.Row
            row = con.execute(sql).fetchone()
            return dict(row) if row else None
    except sqlite3.Error:
        return None


def _timestamp(*values: Any) -> datetime | None:
    for value in values:
        if not value:
            continue
        text = str(value).strip().replace(" ", "T")
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            continue
    return None


def _tech_from_syscfg(machine: str, spec: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    relative = spec.get("syscfg")
    if not relative:
        return {}, None
    path = DATA_ROOT / relative
    cfg = _read_ini(path)
    mach = cfg.get("MachCfg", {})
    axes = {
        name: {
            "range": _num(section.get("Range")),
            "max_speed": _num(section.get("MaxSpeed")),
            "max_acc": _num(section.get("MaxAcc")),
            "pulse_unit": _num(section.get("PulseUint")),
        }
        for name, section in cfg.items()
        if name in {"X", "Y", "Z", "U"}
    }
    tech = {
        "max_power_pct": _num(mach.get("MaxPower")),
        "pwm_freq_hz": _num(mach.get("PWMFreq")),
        "laser_mode": _num(mach.get("LaserMode")),
        "water_protect": mach.get("IfWaterProtect"),
        "door_protect": mach.get("IfOpeningProtect"),
        "autofocus": mach.get("IfZAutofocus"),
        "two_head": mach.get("IfZForTwoHead"),
        "axes": axes,
    }
    return tech, str(path.relative_to(DATA_ROOT))


def _tech_from_param(spec: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    relative = spec.get("oee_param")
    if not relative:
        return {}, None
    path = DATA_ROOT / relative
    if not path.exists():
        return {}, None
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return {}, None
    keys = (
        "powerOnTime",
        "powerOffTime",
        "totalRunTime",
        "totalMachTime",
        "totalMachStopTime",
        "MachStopTime",
        "EXTime",
        "GreenMax",
        "GreenMin",
        "YellowMax",
        "YellowMin",
        "RedMax",
        "RedMin",
        "machNowTime",
        "CloseNowTime",
    )
    tech = {key: data.get(key) for key in keys if key in data}
    return tech, str(path.relative_to(DATA_ROOT))


def _machine_info(machine: str, spec: dict[str, Any], daily: dict[str, Any] | None) -> dict[str, Any]:
    info: dict[str, Any] = {
        "type": spec.get("cut_type"),
        "kind": spec.get("kind"),
        "latest_date": daily.get("report_date") if daily else None,
        "output_qty": daily.get("output_qty") if daily else None,
        "source": daily.get("source") if daily else None,
    }

    machine_db = spec.get("machine_db")
    if machine_db:
        path = DATA_ROOT / machine_db
        plan = _sqlite_row(
            path,
            "SELECT task_name, part_name, part_no, size, layer, material, "
            "plan_cnt, plan_seconds, info_date, info_time "
            "FROM plan_info ORDER BY info_date DESC, info_time DESC, id DESC LIMIT 1",
        )
        done = _sqlite_row(
            path,
            "SELECT task_name, part_name, part_no, size, layer, done_cnt, "
            "done_usedseconds, done_cutedlength, done_badcnt, info_date, info_time "
            "FROM done_info ORDER BY info_date DESC, info_time DESC, id DESC LIMIT 1",
        )
        local = _sqlite_row(
            path,
            "SELECT cut_time, stop_time, on_time, work_time, time_percent, info_date "
            "FROM local_time ORDER BY id DESC LIMIT 1",
        )
        info.update(
            {
                "job": (plan or done or {}).get("task_name"),
                "part_name": (plan or done or {}).get("part_name"),
                "part_no": (plan or done or {}).get("part_no"),
                "size": (plan or done or {}).get("size"),
                "layer": (plan or done or {}).get("layer"),
                "material": (plan or {}).get("material"),
                "plan_qty": (plan or {}).get("plan_cnt"),
                "plan_seconds": (plan or {}).get("plan_seconds"),
                "done_qty_local": (done or {}).get("done_cnt"),
                "cut_time_s": (local or {}).get("cut_time"),
                "stop_time_s": (local or {}).get("stop_time"),
                "on_time_s": (local or {}).get("on_time"),
                "work_time_s": (local or {}).get("work_time"),
                "local_time_date": (local or {}).get("info_date"),
            }
        )
        return {key: _display_text(value) for key, value in info.items()}

    job = fetch_jobs(machine=machine)
    if job:
        row = job[0]
        detail = row.get("detail") or {}
        if isinstance(detail, str):
            detail = {}
        info.update(
            {
                "job": row.get("job_name"),
                "done_qty_local": row.get("output_qty"),
                "part_no": detail.get("part_no") or detail.get("part"),
                "material": detail.get("material"),
                "size": detail.get("size"),
                "layer": detail.get("layer"),
            }
        )
    return {key: _display_text(value) for key, value in info.items()}


def _status(
    last_event: dict[str, Any] | None,
    daily: dict[str, Any] | None,
) -> tuple[str, str, float | None, str | None]:
    event_at = _timestamp(
        (last_event or {}).get("event_time"),
        (last_event or {}).get("report_date"),
    )
    daily_at = _timestamp((daily or {}).get("report_date"))
    last_at = event_at or daily_at
    age_hours = None
    if last_at is not None:
        age_hours = max(0.0, (datetime.now() - last_at).total_seconds() / 3600)

    event_type = str((last_event or {}).get("event_type") or "").upper()
    if last_at is None:
        return "no_data", "No data", None, None
    if age_hours is not None and age_hours <= 12 and "STOP" in event_type:
        return "stopped", "Stopped", age_hours, event_type
    if age_hours is not None and age_hours <= 12 and any(word in event_type for word in ("CUT", "DONE", "START", "RUN")):
        return "running", "Running", age_hours, event_type
    if age_hours is not None and age_hours <= 36:
        return "idle", "Idle", age_hours, event_type or None
    return "offline", "Not updated", age_hours, event_type or None


def fetch_machines() -> list[dict[str, Any]]:
    machines: list[dict[str, Any]] = []
    for spec in MACHINES:
        machine = spec["machine"]
        daily_rows = fetch_daily(machine=machine)
        daily = daily_rows[0] if daily_rows else None
        event_rows = fetch_events(machine=machine, limit=1)
        last_event = event_rows[0] if event_rows else None
        status, label, age_hours, last_event_type = _status(last_event, daily)
        tech, syscfg_source = _tech_from_syscfg(machine, spec)
        param_tech, param_source = _tech_from_param(spec)
        tech.update({key: value for key, value in param_tech.items() if value is not None})
        config_sources = [source for source in (syscfg_source, param_source) if source]
        info = _machine_info(machine, spec, daily)

        machines.append(
            {
                "machine": machine,
                "cut_type": spec.get("cut_type"),
                "status": status,
                "status_label": label,
                "age_hours": age_hours,
                "last_event_type": last_event_type,
                "last_event_time": (last_event or {}).get("event_time"),
                "last_event_message": (last_event or {}).get("message"),
                "oee": daily.get("oee") if daily else None,
                "run_s": (daily or {}).get("on_s") or (daily or {}).get("cut_s"),
                "availability": daily.get("availability") if daily else None,
                "performance": daily.get("performance") if daily else None,
                "quality": daily.get("quality") if daily else None,
                "info": info,
                "technical": tech,
                "energy": {
                    "source": " · ".join(config_sources) if config_sources else None,
                    "max_power_pct": tech.get("max_power_pct"),
                    "pwm_freq_hz": tech.get("pwm_freq_hz"),
                    "has_live_measurement": False,
                    "note": "No kWh/voltage/current columns in the database; power comes from SysCfg.ini and energy is estimated.",
                },
            }
        )
    return machines
