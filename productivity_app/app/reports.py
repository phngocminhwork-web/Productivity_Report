from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pandas as pd

from .config import EXPORT_DIR, MACHINES


def pct(value: Any) -> str:
    if value is None:
        return ""
    try:
        return f"{float(value) * 100:.1f}%"
    except (TypeError, ValueError):
        return ""


def number(value: Any) -> str:
    if value is None:
        return ""
    try:
        return f"{float(value):,.0f}"
    except (TypeError, ValueError):
        return escape(str(value))


DASHBOARD_CSS = """
:root {
  --bg: #f6f7f9;
  --card: #ffffff;
  --ink: #17202a;
  --muted: #6b7280;
  --line: #e5e9f0;
  --soft: #f3f5f9;
  --brand: #2563eb;
  --brand-soft: #eef2ff;
  --green: #15803d;
  --green-soft: #ecfdf3;
  --amber: #b45309;
  --amber-soft: #fffbeb;
  --red: #b91c1c;
  --red-soft: #fef2f2;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink); font-family: "Segoe UI", Inter, system-ui, sans-serif; font-size: 14px; }
a { color: inherit; text-decoration: none; }
.app { display: grid; grid-template-columns: 224px minmax(0, 1fr); min-height: 100vh; }
.sidebar { background: var(--card); border-right: 1px solid var(--line); padding: 22px 16px; position: sticky; top: 0; height: 100vh; display: flex; flex-direction: column; }
.brand { display: flex; align-items: center; gap: 10px; padding: 0 6px 24px; }
.brand-mark { width: 32px; height: 32px; border-radius: 8px; background: var(--ink); color: #fff; display: grid; place-items: center; font-weight: 800; font-size: 12px; }
.brand strong { display: block; font-size: 14px; }
.brand span { display: block; font-size: 11px; color: var(--muted); }
.nav-label { font-size: 10px; color: #9aa3b2; letter-spacing: .12em; text-transform: uppercase; margin: 16px 8px 8px; }
.nav { display: grid; gap: 3px; }
.nav a { display: flex; align-items: center; gap: 10px; padding: 9px 10px; border-radius: 8px; color: #4b5563; font-weight: 600; font-size: 13px; }
.nav a:hover { background: var(--soft); }
.nav a.active { background: var(--brand-soft); color: var(--brand); }
.nav svg { width: 17px; height: 17px; flex: none; }
.machine-link { display: flex; align-items: center; justify-content: space-between; font-size: 12px; padding: 7px 10px; border-radius: 7px; color: #4b5563; }
.machine-link:hover { background: var(--soft); }
.machine-link.active { color: var(--brand); font-weight: 700; }
.machine-link small { color: #9aa3b2; font-weight: 500; }
.sidebar-foot { margin-top: auto; padding: 12px 9px 0; border-top: 1px solid var(--line); color: #9aa3b2; font-size: 11px; line-height: 1.6; }
.main { min-width: 0; padding: 26px 32px 40px; max-width: 1560px; width: 100%; }
.topbar { display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; margin-bottom: 22px; }
.eyebrow { font-size: 10px; letter-spacing: .14em; text-transform: uppercase; color: var(--brand); font-weight: 800; margin-bottom: 6px; }
.topbar h1 { margin: 0; font-size: 24px; letter-spacing: -.02em; }
.topbar p { margin: 5px 0 0; color: var(--muted); font-size: 13px; }
.top-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
.filter-form { display: flex; align-items: center; gap: 6px; background: var(--card); border: 1px solid var(--line); border-radius: 9px; padding: 5px; }
.filter-form input, .filter-form select { border: 0; background: transparent; color: var(--ink); font: inherit; font-size: 12px; padding: 6px 7px; border-radius: 6px; }
.filter-form input:hover, .filter-form select:hover { background: var(--soft); }
.btn { display: inline-flex; align-items: center; justify-content: center; padding: 8px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--card); color: var(--ink); font-size: 12px; font-weight: 700; cursor: pointer; }
.btn:hover { border-color: #cbd5e1; }
.btn-primary { background: var(--ink); color: #fff; border-color: var(--ink); }
.btn-link { border: 0; background: transparent; color: var(--brand); padding: 6px 7px; }
.quick { display: flex; gap: 3px; }
.quick button { border: 0; background: transparent; color: var(--muted); font-size: 11px; font-weight: 700; padding: 6px 7px; border-radius: 6px; cursor: pointer; }
.quick button:hover { background: var(--soft); color: var(--ink); }
.summary { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 16px; }
.stat { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 15px 16px; }
.stat.primary { border-left: 3px solid var(--brand); }
.stat .label { color: var(--muted); font-size: 11px; font-weight: 600; }
.stat .value { font-size: 25px; font-weight: 750; letter-spacing: -.02em; margin: 7px 0 5px; }
.stat .meta { color: #9aa3b2; font-size: 11px; display: flex; align-items: center; gap: 6px; }
.delta { font-weight: 700; }
.delta.up { color: var(--green); }
.delta.down { color: var(--red); }
.delta.flat { color: #9aa3b2; }
.track { height: 6px; border-radius: 99px; background: #edf0f4; overflow: hidden; margin-top: 10px; }
.fill { display: block; height: 100%; border-radius: 99px; background: var(--brand); }
.fill.green { background: var(--green); }
.fill.amber { background: var(--amber); }
.fill.red { background: var(--red); }
.grid { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, .9fr); gap: 16px; margin-bottom: 16px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 17px 18px; min-width: 0; }
.card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.card-head h2 { margin: 0; font-size: 14px; }
.card-head span { color: #9aa3b2; font-size: 11px; }
.list { display: grid; }
.list-item { display: grid; grid-template-columns: 68px minmax(0, 1fr) auto; gap: 12px; align-items: center; padding: 10px 0; border-top: 1px solid #f0f2f5; }
.list-item:first-child { border-top: 0; }
.date-chip { background: var(--soft); border-radius: 7px; padding: 6px 5px; text-align: center; color: var(--muted); font-size: 10px; line-height: 1.35; }
.date-chip strong { display: block; color: var(--ink); font-size: 13px; }
.item-title { font-size: 13px; font-weight: 650; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.item-sub { color: #9aa3b2; font-size: 11px; margin-top: 3px; }
.item-value { font-size: 13px; font-weight: 700; text-align: right; white-space: nowrap; }
.pill { display: inline-block; padding: 2px 7px; border-radius: 99px; background: var(--soft); color: #4b5563; font-size: 10px; font-weight: 700; margin-right: 5px; }
.meter { display: grid; grid-template-columns: 72px minmax(0, 1fr) 54px; gap: 10px; align-items: center; margin: 11px 0; font-size: 12px; }
.meter-name { font-weight: 650; }
.meter-track { position: relative; height: 8px; background: #edf0f4; border-radius: 99px; overflow: hidden; }
.meter-target { position: absolute; left: 85%; top: 0; bottom: 0; width: 1px; background: #94a3b8; }
.meter-value { text-align: right; color: var(--muted); font-variant-numeric: tabular-nums; }
.hour-chart { display: flex; align-items: flex-end; gap: 3px; height: 74px; margin-top: 16px; padding-top: 8px; border-top: 1px solid #f0f2f5; }
.hour-col { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 4px; height: 100%; }
.hour-bar { width: 100%; max-width: 22px; background: #dbeafe; border-radius: 3px 3px 0 0; min-height: 2px; }
.hour-label { font-size: 9px; color: #9aa3b2; }
.notice { display: flex; gap: 10px; padding: 10px 0; border-top: 1px solid #f0f2f5; }
.notice:first-child { border-top: 0; }
.dot { width: 8px; height: 8px; border-radius: 50%; margin-top: 5px; flex: none; background: #94a3b8; }
.dot.error { background: var(--red); }
.dot.warn { background: var(--amber); }
.dot.info { background: var(--brand); }
.dot.ok { background: var(--green); }
.notice-body { min-width: 0; }
.notice-title { font-size: 12px; font-weight: 650; }
.notice-meta { color: #9aa3b2; font-size: 11px; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.week { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.day { border: 1px solid var(--line); border-radius: 9px; padding: 10px; background: #fcfcfd; }
.day.latest { border-color: #bfdbfe; background: var(--brand-soft); }
.day-name { color: var(--muted); font-size: 10px; text-transform: uppercase; letter-spacing: .06em; }
.day-num { font-size: 17px; font-weight: 750; margin: 3px 0 8px; }
.day-value { font-size: 11px; color: var(--muted); }
.day .track { margin-top: 7px; }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th, td { padding: 8px 9px; text-align: left; border-bottom: 1px solid #f0f2f5; white-space: nowrap; }
th { color: #9aa3b2; font-size: 10px; letter-spacing: .07em; text-transform: uppercase; font-weight: 700; }
tbody tr:hover { background: #fafbfc; }
.badge { display: inline-block; padding: 2px 7px; border-radius: 99px; font-size: 10px; font-weight: 700; }
.badge.ok { background: var(--green-soft); color: var(--green); }
.badge.warn { background: var(--amber-soft); color: var(--amber); }
.badge.error { background: var(--red-soft); color: var(--red); }
.badge.info { background: var(--brand-soft); color: var(--brand); }
.empty { color: #9aa3b2; padding: 20px 2px; font-size: 12px; }
.footer { color: #9aa3b2; font-size: 11px; margin-top: 14px; }
@media (max-width: 1180px) { .summary { grid-template-columns: repeat(2, minmax(0, 1fr)); } .grid { grid-template-columns: 1fr; } }
@media (max-width: 820px) { .app { grid-template-columns: 1fr; } .sidebar { position: static; height: auto; border-right: 0; border-bottom: 1px solid var(--line); } .main { padding: 18px; } .topbar { flex-direction: column; } .top-actions { justify-content: flex-start; } .week { grid-template-columns: repeat(4, 1fr); } }
"""

DASHBOARD_JS = """
const form = document.getElementById('filter-form');
document.querySelectorAll('[data-days]').forEach(function (button) {
  button.addEventListener('click', function () {
    const days = parseInt(button.dataset.days, 10);
    const end = document.body.dataset.latestDate || new Date().toISOString().slice(0, 10);
    const endDate = new Date(end + 'T00:00:00');
    const startDate = new Date(endDate.getTime() - (days - 1) * 86400000);
    document.getElementById('start').value = startDate.toISOString().slice(0, 10);
    document.getElementById('end').value = end;
    form.submit();
  });
});
"""

ICONS = {
    "overview": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>',
    "schedule": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4M16 3v4M3 10h18"/></svg>',
    "progress": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>',
    "notify": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/></svg>',
    "table": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 10v10M15 10v10"/></svg>',
}


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def total(key: str, cast: type = float) -> float:
        return sum(cast(row.get(key) or 0) for row in rows)

    def average(key: str) -> float | None:
        values = [float(row[key]) for row in rows if row.get(key) is not None]
        return sum(values) / len(values) if values else None

    return {
        "cut": total("cut_s", int),
        "stop": total("stop_s", int),
        "on": total("on_s", int),
        "plan": total("plan_min", int),
        "output": total("output_qty"),
        "good": total("good_qty"),
        "bad": total("bad_qty"),
        "availability": average("availability"),
        "performance": average("performance"),
        "quality": average("quality"),
        "oee": average("oee"),
        "days": len({row.get("report_date") for row in rows}),
    }


def _delta_html(current: float | None, previous: float | None, kind: str = "relative", lower_better: bool = False) -> str:
    if current is None or previous is None:
        return '<span class="delta flat">no prior range</span>'
    diff = current - previous
    if kind == "pp":
        magnitude = f"{abs(diff) * 100:.1f}pp"
    elif previous == 0:
        magnitude = "—"
    else:
        magnitude = f"{abs(diff) / abs(previous) * 100:.1f}%"
    if abs(diff) < 1e-9:
        return '<span class="delta flat">→ 0.0 vs prior</span>'
    good = diff < 0 if lower_better else diff > 0
    cls = "up" if good else "down"
    arrow = "▲" if good else "▼"
    return f'<span class="delta {cls}">{arrow} {magnitude} vs prior</span>'


def _truncate(value: Any, limit: int = 46) -> str:
    text = str(value or "")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _bar(ratio: float, tone: str = "") -> str:
    width = max(0.0, min(100.0, ratio * 100))
    return f'<span class="track"><span class="fill {tone}" style="width:{width:.1f}%"></span></span>'


def _stat(label: str, value: str, meta: str, ratio: float | None = None, tone: str = "", primary: bool = False) -> str:
    bar = _bar(ratio, tone) if ratio is not None else ""
    return f"""<div class="stat{' primary' if primary else ''}">
<div class="label">{escape(label)}</div><div class="value">{escape(value)}</div>
<div class="meta">{meta}</div>{bar}</div>"""


def _schedule(jobs: list[dict[str, Any]]) -> str:
    if not jobs:
        return '<div class="empty">No jobs in this range. Re-ingest to refresh.</div>'
    items = []
    for row in jobs[:6]:
        report_date = str(row.get("report_date") or "")
        try:
            parsed = date.fromisoformat(report_date)
            day_label = f"{parsed.strftime('%b')}<strong>{parsed.day:02d}</strong>"
        except ValueError:
            day_label = f"<strong>—</strong>{escape(report_date)}"
        title = _truncate(row.get("job_name") or "Untitled job")
        meta = f'<span class="pill">{escape(str(row.get("machine") or ""))}</span>{escape(str(row.get("source") or ""))}'
        items.append(
            f"""<div class="list-item">
<div class="date-chip">{day_label}</div>
<div><div class="item-title" title="{escape(str(row.get('job_name') or ''))}">{escape(title)}</div><div class="item-sub">{meta}</div></div>
<div class="item-value">{number(row.get('output_qty')) or '—'}</div>
</div>"""
        )
    return '<div class="list">' + "".join(items) + "</div>"


def _performance(machine_rows: list[dict[str, Any]], hourly: list[dict[str, Any]]) -> str:
    averages: dict[str, list[float]] = defaultdict(list)
    for row in machine_rows:
        if row.get("oee") is not None:
            averages[str(row.get("machine") or "")].append(float(row["oee"]))
    names = [spec["machine"] for spec in MACHINES]
    names.extend(sorted(set(averages) - set(names)))
    meters = []
    for machine in names:
        values = averages.get(machine, [])
        oee = sum(values) / len(values) if values else 0.0
        tone = "green" if oee >= 0.85 else "amber" if oee >= 0.6 else "red"
        meters.append(
            f"""<div class="meter"><span class="meter-name">{escape(machine)}</span>
<span class="meter-track"><span class="fill {tone}" style="width:{oee * 100:.1f}%"></span><span class="meter-target"></span></span>
<span class="meter-value">{pct(oee) if values else '—'}</span></div>"""
        )
    buckets: dict[int, float] = defaultdict(float)
    for row in hourly:
        try:
            hour = int(row.get("hour") or 0)
        except (TypeError, ValueError):
            continue
        buckets[hour - hour % 2] += float(row.get("output_qty") or 0)
    maximum = max(buckets.values(), default=0) or 1
    columns = []
    for hour in range(0, 24, 2):
        height = max(2, buckets[hour] / maximum * 100)
        columns.append(
            f'<div class="hour-col"><span class="hour-bar" style="height:{height:.1f}%" title="{hour:02d}:00 {buckets[hour]:,.0f}"></span><span class="hour-label">{hour:02d}</span></div>'
        )
    return "".join(meters) + '<div class="hour-chart">' + "".join(columns) + "</div>"


def _progress(machine_rows: list[dict[str, Any]]) -> str:
    latest: dict[str, dict[str, Any]] = {}
    for row in machine_rows:
        machine = str(row.get("machine") or "")
        if not machine:
            continue
        current = latest.get(machine)
        if current is None or str(row.get("report_date") or "") > str(current.get("report_date") or ""):
            latest[machine] = row
    names = [spec["machine"] for spec in MACHINES]
    names.extend(sorted(set(latest) - set(names)))
    rows = []
    for machine in names:
        row = latest.get(machine)
        if row is None:
            rows.append(f'<div class="meter"><span class="meter-name">{escape(machine)}</span><span class="meter-track"></span><span class="meter-value">—</span></div>')
            continue
        plan = float(row.get("plan_min") or 0)
        cut = float(row.get("cut_s") or 0) / 60
        ratio = cut / plan if plan > 0 else (float(row["oee"]) if row.get("oee") is not None else 0)
        tone = "green" if ratio >= 0.85 else "amber" if ratio >= 0.6 else "red"
        rows.append(
            f"""<div class="meter"><span class="meter-name">{escape(machine)}</span>
<span class="meter-track"><span class="fill {tone}" style="width:{min(100, max(0, ratio * 100)):.1f}%"></span></span>
<span class="meter-value">{pct(ratio) if plan > 0 or row.get('oee') is not None else '—'}</span></div>"""
        )
    return "".join(rows)


def _notifications(events: list[dict[str, Any]]) -> str:
    if not events:
        return '<div class="empty">No notifications.</div>'
    severity_class = {"error": "error", "warning": "warn", "warn": "warn", "info": "info", "ok": "ok"}
    items = []
    for row in events[:6]:
        severity = str(row.get("severity") or "info").lower()
        cls = severity_class.get(severity, "info")
        title = f'{escape(str(row.get("event_type") or "event"))} · {escape(str(row.get("machine") or ""))}'
        meta = f'{escape(str(row.get("report_date") or ""))} {escape(str(row.get("event_time") or ""))} · {escape(_truncate(row.get("message") or "", 68))}'
        items.append(
            f'<div class="notice"><span class="dot {cls}"></span><div class="notice-body"><div class="notice-title">{title}</div><div class="notice-meta">{meta}</div></div></div>'
        )
    return "".join(items)


def _week(daily: list[dict[str, Any]]) -> str:
    if not daily:
        return '<div class="empty">No daily data.</div>'
    date_strings = sorted({str(row.get("report_date")) for row in daily if row.get("report_date")})
    try:
        latest = date.fromisoformat(date_strings[-1])
    except ValueError:
        return '<div class="empty">Invalid date in data.</div>'
    totals: dict[str, float] = defaultdict(float)
    for row in daily:
        totals[str(row.get("report_date"))] += float(row.get("output_qty") or 0)
    maximum = max(totals.values(), default=0) or 1
    days = []
    for offset in range(6, -1, -1):
        current = latest - timedelta(days=offset)
        key = current.isoformat()
        ratio = totals[key] / maximum
        cls = " latest" if offset == 0 else ""
        days.append(
            f"""<div class="day{cls}"><div class="day-name">{current.strftime('%a')}</div>
<div class="day-num">{current.day:02d}</div><div class="day-value">{number(totals[key]) or '0'} units</div>
{_bar(ratio)}</div>"""
        )
    return '<div class="week">' + "".join(days) + "</div>"


def _daily_table(daily: list[dict[str, Any]]) -> str:
    if not daily:
        return '<div class="empty">No daily rows. Click Re-ingest.</div>'
    rows = []
    for row in daily[:30]:
        rows.append(
            "<tr>"
            f"<td>{escape(str(row.get('report_date') or ''))}</td>"
            f"<td>{escape(str(row.get('machine') or ''))}</td>"
            f"<td>{escape(str(row.get('cut_type') or ''))}</td>"
            f"<td>{float(row.get('cut_s') or 0) / 3600:,.1f}h</td>"
            f"<td>{float(row.get('stop_s') or 0) / 3600:,.1f}h</td>"
            f"<td>{number(row.get('output_qty'))}</td>"
            f"<td>{pct(row.get('oee')) or '—'}</td>"
            f"<td>{escape(str(row.get('source') or ''))}</td>"
            "</tr>"
        )
    return (
        '<div style="overflow-x:auto"><table><thead><tr><th>Date</th><th>Machine</th><th>Type</th>'
        '<th>Cut</th><th>Stop</th><th>Output</th><th>OEE</th><th>Source</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )


def render_dashboard(
    daily: list[dict[str, Any]],
    hourly: list[dict[str, Any]],
    jobs: list[dict[str, Any]],
    events: list[dict[str, Any]],
    filters: dict[str, str],
    previous_daily: list[dict[str, Any]] | None = None,
    machine_rows: list[dict[str, Any]] | None = None,
    health: dict[str, Any] | None = None,
) -> str:
    current = _metrics(daily)
    previous = _metrics(previous_daily) if previous_daily else None

    def prev(key: str) -> float | None:
        return previous[key] if previous else None

    machine_data = machine_rows if machine_rows is not None else daily
    latest_dates = [str(row.get("report_date")) for row in machine_data if row.get("report_date")]
    latest_date = max(latest_dates) if latest_dates else date.today().isoformat()
    last_ingest = (health or {}).get("last_ingest") or {}
    last_sync = str(last_ingest.get("finished_at") or "not yet ingested")
    query = urlencode(
        {
            "start": filters.get("start", ""),
            "end": filters.get("end", ""),
            "cut_type": filters.get("cut_type", "all"),
            "machine": filters.get("machine", "all"),
        }
    )
    range_label = f"{filters.get('start') or 'all'} → {filters.get('end') or 'latest'}"
    selected_machine = filters.get("machine", "all")
    machine_links = []
    for spec in MACHINES:
        machine = spec["machine"]
        href = f'/?machine={machine}&cut_type={spec["cut_type"]}'
        active = " active" if selected_machine == machine else ""
        machine_links.append(
            f'<a class="machine-link{active}" href="{escape(href)}">{escape(machine)}<small>{escape(spec["cut_type"])}</small></a>'
        )
    oee = current["oee"]
    oee_ratio = max(0.0, min(1.0, float(oee or 0)))
    stop_ratio = 1 - max(0.0, min(1.0, current["stop"] / (current["on"] or 1))) if current["on"] else 0

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,"><title>EM Productivity Dashboard</title>
<style>{DASHBOARD_CSS}</style></head>
<body data-latest-date="{escape(latest_date)}">
<div class="app">
<aside class="sidebar">
  <div class="brand"><span class="brand-mark">EM</span><span><strong>Productivity</strong><span>shopfloor operations</span></span></div>
  <div class="nav-label">Workspace</div>
  <nav class="nav">
    <a class="active" href="#overview">{ICONS['overview']}Overview</a>
    <a href="#schedule">{ICONS['schedule']}Work schedule</a>
    <a href="#progress">{ICONS['progress']}Progress tracking</a>
    <a href="#notifications">{ICONS['notify']}Notifications</a>
    <a href="#daily">{ICONS['table']}Daily data</a>
  </nav>
  <div class="nav-label">Machines</div>
  <a class="machine-link{' active' if selected_machine == 'all' else ''}" href="/">All machines<small>4</small></a>
  {''.join(machine_links)}
  <div class="sidebar-foot">Source: EM_04 / EM_06 / EM_07 / EM_08<br>Last ingest {escape(last_sync)}</div>
</aside>
<main class="main" id="overview">
  <header class="topbar">
    <div><div class="eyebrow">Productivity · Overview</div><h1>Shopfloor productivity</h1><p>Schedule, progress, notifications and performance in one view.</p></div>
    <div class="top-actions">
      <div class="quick"><button type="button" data-days="7">7D</button><button type="button" data-days="30">30D</button><button type="button" data-days="90">90D</button></div>
      <form class="filter-form" id="filter-form" method="get" action="/">
        <input type="date" name="start" id="start" value="{escape(filters.get('start',''))}" aria-label="From date">
        <input type="date" name="end" id="end" value="{escape(filters.get('end',''))}" aria-label="To date">
        <select name="cut_type" aria-label="Cut type">{_options(['all','vamp','detail'], filters.get('cut_type','all'))}</select>
        <select name="machine" aria-label="Machine">{_options(['all','EM_04','EM_06','EM_07','EM_08'], selected_machine)}</select>
        <button class="btn btn-link" type="submit">Apply</button>
      </form>
      <a class="btn" href="/api/ingest" onclick="return confirm('Re-ingest data now?')">Re-ingest</a>
      <a class="btn" href="/export/html?{escape(query)}">HTML</a>
      <a class="btn btn-primary" href="/export/excel?{escape(query)}">Excel</a>
    </div>
  </header>
  <section class="summary">
    {_stat('Average OEE', pct(oee) or '—', _delta_html(current['oee'], prev('oee'), 'pp'), oee_ratio, 'green', True)}
    {_stat('Output', number(current['output']), _delta_html(current['output'], prev('output')))}
    {_stat('Cut time', f"{current['cut'] / 3600:,.1f}h", _delta_html(current['cut'], prev('cut')))}
    {_stat('Stop time', f"{current['stop'] / 3600:,.1f}h", _delta_html(current['stop'], prev('stop'), lower_better=True), stop_ratio, 'red')}
  </section>
  <section class="grid">
    <article class="card" id="schedule"><div class="card-head"><h2>Work schedule</h2><span>latest jobs · {len(jobs):,} in range</span></div>{_schedule(jobs)}</article>
    <article class="card"><div class="card-head"><h2>Performance insights</h2><span>OEE vs 85% target</span></div>{_performance(machine_data, hourly)}</article>
  </section>
  <section class="grid">
    <article class="card" id="progress"><div class="card-head"><h2>Progress tracking</h2><span>latest shift vs plan</span></div>{_progress(machine_data)}</article>
    <article class="card" id="notifications"><div class="card-head"><h2>Notifications</h2><span>{len(events):,} events</span></div>{_notifications(events)}</article>
  </section>
  <section class="card" style="margin-bottom:16px"><div class="card-head"><h2>Week activity</h2><span>output by day · ending {escape(latest_date)}</span></div>{_week(daily)}</section>
  <section class="card" id="daily"><div class="card-head"><h2>Daily data</h2><span>{escape(range_label)} · latest 30 rows</span></div>{_daily_table(daily)}</section>
  <div class="footer">Scope: {len(daily):,} daily · {len(hourly):,} hourly · {len(jobs):,} jobs · {len(events):,} events.</div>
</main>
</div>
<script>{DASHBOARD_JS}</script>
</body></html>"""


def _options(values: list[str], selected: str) -> str:
    return "\n".join(
        f'<option value="{value}"{" selected" if value == selected else ""}>{value}</option>'
        for value in values
    )


def render_html_report(
    daily: list[dict[str, Any]],
    hourly: list[dict[str, Any]],
    jobs: list[dict[str, Any]],
    filters: dict[str, str],
) -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><link rel="icon" href="data:,"><title>EM Productivity Report</title>
<style>body {{ font-family: Segoe UI, sans-serif; margin: 24px; }} table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #d1d5db; padding: 5px 7px; font-size: 12px; }} th {{ background: #eef2ff; }}</style>
</head><body>
<h1>EM Productivity Report</h1>
<p>Filter: {escape(str(filters))}</p>
<h2>Daily</h2>{_table_html(daily)}
<h2>Hourly</h2>{_table_html(hourly[:500])}
<h2>Jobs</h2>{_table_html(jobs[:500])}
</body></html>"""


def _table_html(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "<p>No data</p>"
    columns = list(rows[0].keys())
    head = "".join(f"<th>{escape(column)}</th>" for column in columns)
    body = "\n".join(
        "<tr>" + "".join(f"<td>{escape(str(row.get(column) or ''))}</td>" for column in columns) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def write_excel_export(
    daily: list[dict[str, Any]],
    hourly: list[dict[str, Any]],
    jobs: list[dict[str, Any]],
    events: list[dict[str, Any]],
) -> Path:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = EXPORT_DIR / "productivity_report.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        pd.DataFrame(daily).to_excel(writer, sheet_name="Daily", index=False)
        pd.DataFrame(hourly).to_excel(writer, sheet_name="Hourly", index=False)
        pd.DataFrame(jobs).to_excel(writer, sheet_name="Jobs", index=False)
        pd.DataFrame(events).to_excel(writer, sheet_name="Events", index=False)
    return path
