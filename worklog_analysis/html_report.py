from __future__ import annotations

import calendar
import json
import math
from datetime import date, datetime
from html import escape

from .analyzer import DAY_SHIFT, NIGHT_SHIFT, shift_label

ACCENT = "#0f6e6e"
ACCENT_SOFT = "#cfe6e6"
WARN = "#b45309"
WARN_SOFT = "#fde9d0"
BAD = "#b91c1c"
BAD_SOFT = "#fbe0e0"
GOOD = "#15803d"
GOOD_SOFT = "#dff2e3"
INK = "#1b2430"
MUTED = "#67727f"
LINE = "#dde3e8"

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#f4f6f8;color:#1b2430;font:14px/1.55 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:1220px;margin:0 auto;padding:28px 24px 64px}
header.top{background:#10202b;color:#fff;border-radius:16px;padding:26px 30px;margin-bottom:22px}
header.top h1{margin:0 0 6px;font-size:26px;letter-spacing:-.3px}
header.top .sub{color:#a9bcc7;font-size:13px}
.meta{display:flex;flex-wrap:wrap;gap:10px 26px;margin-top:16px;font-size:12.5px;color:#cfe0e8}
.meta b{color:#fff;font-weight:600}
section{background:#fff;border:1px solid #e4e9ee;border-radius:14px;padding:22px 24px;margin-bottom:20px}
h2{font-size:17px;margin:0 0 4px;letter-spacing:-.2px}
h2 .tag{font-size:11px;font-weight:600;color:#0f6e6e;background:#e5f2f2;border-radius:999px;padding:3px 9px;margin-left:8px;vertical-align:2px}
.note{color:#67727f;font-size:12.5px;margin:2px 0 16px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:20px}
.kpi{background:#fff;border:1px solid #e4e9ee;border-radius:12px;padding:14px 16px}
.kpi .lbl{font-size:11.5px;text-transform:uppercase;letter-spacing:.5px;color:#67727f}
.kpi .val{font-size:25px;font-weight:650;margin-top:4px;letter-spacing:-.6px}
.kpi .m{font-size:11.5px;color:#8792a0;margin-top:2px}
.kpi.good .val{color:#15803d}.kpi.warn .val{color:#b45309}.kpi.accent .val{color:#0f6e6e}
.findings{margin:0;padding-left:0;list-style:none}
.findings li{position:relative;padding:9px 0 9px 30px;border-bottom:1px dashed #e7ecf0;font-size:13.6px}
.findings li:last-child{border-bottom:0}
.findings li:before{content:"";position:absolute;left:6px;top:16px;width:8px;height:8px;border-radius:50%;background:#0f6e6e}
.findings li.warn:before{background:#b45309}
.findings li.bad:before{background:#b91c1c}
.findings b{font-weight:650}
table{width:100%;border-collapse:collapse;font-size:12.8px}
th,td{padding:7px 9px;text-align:right;border-bottom:1px solid #edf1f4;white-space:nowrap}
th{background:#f7f9fa;color:#4b5763;font-weight:600;font-size:11.5px;text-transform:uppercase;letter-spacing:.35px;position:sticky;top:0}
th:first-child,td:first-child{text-align:left}
tbody tr:hover{background:#f6fbfb}
.scroll{overflow:auto;max-height:520px;border:1px solid #edf1f4;border-radius:10px}
td.num,th.num{font-variant-numeric:tabular-nums}
.pill{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11px;font-weight:600}
.pill.g{background:#dff2e3;color:#15803d}.pill.w{background:#fde9d0;color:#b45309}.pill.b{background:#fbe0e0;color:#b91c1c}
.grid2{display:grid;grid-template-columns:1.25fr .75fr;gap:18px}
.grid3{display:grid;grid-template-columns:1fr 1fr;gap:18px}
svg{width:100%;height:auto;display:block}
.legend{display:flex;gap:18px;font-size:12px;color:#67727f;margin-top:8px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}
.defs{font-size:12.6px;color:#4b5763;line-height:1.7}
.defs b{color:#1b2430}
.tagbad{color:#b91c1c;font-weight:600}
tr.clickable{cursor:pointer}
tr.clickable td:first-child:before{content:"▸ ";color:#0f6e6e;font-size:11px}
tr.clickable.open td:first-child:before{content:"▾ "}
tr.clickable:hover td{background:#eef8f8}
tr.hour-detail>td{padding:0;background:#fbfdfd;white-space:normal}
.hour-box{padding:12px 18px 16px;border-left:3px solid #0f6e6e;margin:6px 8px 10px}
.hour-box b{display:block;margin-bottom:8px;color:#0f6e6e;font-size:12.5px}
.hour-box table{font-size:12px;width:auto;min-width:660px}
.hour-box td,.hour-box th{padding:5px 12px}
.hour-box svg{max-width:760px;margin:2px 0 12px}
.calendar{margin:6px 0 4px}
.cal-controls{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:2px 0 14px;font-size:12.5px;color:#4b5763}
.cal-controls label{display:flex;gap:6px;align-items:center}
.cal-select{border:1px solid #cbd6db;border-radius:6px;padding:4px 8px;font:inherit;font-size:12.5px;color:#1b2430;background:#fff}
.cal-hint{color:#8792a0}
.cal-empty{padding:18px;border:1px dashed #cbd6db;border-radius:7px;color:#8792a0;font-size:12.5px;text-align:center}
.cal-month{margin-bottom:20px}
.cal-title{font-size:13px;font-weight:700;color:#1b2430;margin-bottom:8px}
.cal-grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:6px}
.cal-head{font-size:11px;color:#67727f;text-align:center;padding:2px 0}
.cal-day{min-height:72px;border:1px solid #d9e2e6;border-radius:7px;padding:6px 7px;background:#fff;font-size:11px;line-height:1.35}
.cal-day b{display:block;font-size:12px;color:#1b2430}
.cal-day .cal-val{display:block;font-weight:700;color:#0f6e6e}
.cal-day .cal-util{display:block;color:#8792a0}
.cal-day.empty{background:#f6f8f9;color:#aeb8c2}
.cal-day.active{cursor:pointer;border-color:#8fc7c7;box-shadow:inset 0 0 0 1px #cfe6e6}
.cal-day.active:hover{background:#eef8f8}
.cal-day.active.open{background:#dff2e3;border-color:#0f6e6e}
.cal-detail{margin-top:8px}
.cal-detail:empty{display:none}
footer{color:#8792a0;font-size:11.5px;text-align:center;margin-top:8px}
@media(max-width:900px){.kpis{grid-template-columns:repeat(2,1fr)}.grid2,.grid3{grid-template-columns:1fr}}
@media print{body{background:#fff}section{break-inside:avoid;border-color:#ccc}.scroll{max-height:none}header.top{background:#10202b!important;-webkit-print-color-adjust:exact}}
"""


def _num(value, digits=0):
    if value is None:
        return "–"
    return f"{value:,.{digits}f}"


def _pairs(value, digits=1):
    return _num(value or 0, digits)


def _pct(value, digits=1):
    return "–" if value is None else f"{value * 100:.{digits}f}%"


def _mins(seconds):
    if seconds is None:
        return "–"
    return f"{seconds / 60:,.0f} m"


def _dur(seconds):
    if seconds is None:
        return "–"
    if seconds < 60:
        return f"{seconds:.0f}s"
    if seconds < 3600:
        return f"{seconds / 60:.0f} min"
    return f"{seconds / 3600:.1f} h"


def _tone(value, good, warn):
    if value is None:
        return ""
    if value >= good:
        return "good"
    if value >= warn:
        return "warn"
    return "bad"


def _kpi(label, value, meta, tone=""):
    return (
        f'<div class="kpi {tone}"><div class="lbl">{escape(label)}</div>'
        f'<div class="val">{value}</div><div class="m">{escape(meta)}</div></div>'
    )


def _nice_max(value):
    if value <= 0:
        return 1
    step = 10 ** int(math.floor(math.log10(value)))
    for factor in (1, 2, 2.5, 5, 10):
        candidate = step * factor
        if candidate >= value:
            return candidate
    return step * 10


def _svg_daily(days):
    rows = list(days.values())
    if not rows:
        return ""
    width, height = 1120, 300
    left, right, top, bottom = 58, 46, 16, 36
    plot_w = width - left - right
    plot_h = height - top - bottom
    max_pairs = _nice_max(max(row.pairs for row in rows))
    step = plot_w / len(rows)
    bar_w = max(4.0, step * 0.66)

    def y_pairs(value):
        return top + plot_h - (value / max_pairs) * plot_h

    def y_util(value):
        return top + plot_h - value * plot_h

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Sản lượng và hiệu suất thời gian theo ngày">']
    for index in range(5):
        value = max_pairs * index / 4
        y = y_pairs(value)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{LINE}" stroke-width="1"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="10.5" fill="{MUTED}">{value:,.0f}</text>')
    for index in range(5):
        value = index / 4
        y = y_util(value)
        parts.append(f'<text x="{width - right + 8}" y="{y + 4:.1f}" font-size="10.5" fill="{WARN}">{value * 100:.0f}%</text>')
    for index, row in enumerate(rows):
        x = left + index * step + (step - bar_w) / 2
        y = y_pairs(row.pairs)
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{top + plot_h - y:.1f}" rx="2" fill="{ACCENT}" opacity=".82">'
            f'<title>{row.day}: {row.pieces:,.0f} chi tiết · {row.pairs:,.1f} đôi · {row.cycles} lượt · cắt {row.cut_s / 3600:.1f}h</title></rect>'
        )
        if index % max(1, len(rows) // 8) == 0:
            parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{height - 12}" text-anchor="middle" font-size="10" fill="{MUTED}">{row.day[5:]}</text>')
    points = " ".join(
        f"{left + index * step + step / 2:.1f},{y_util(row.cut_utilization or 0):.1f}"
        for index, row in enumerate(rows)
    )
    parts.append(f'<polyline points="{points}" fill="none" stroke="{WARN}" stroke-width="2"/>')
    for index, row in enumerate(rows):
        cx = left + index * step + step / 2
        cy = y_util(row.cut_utilization or 0)
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.6" fill="#fff" stroke="{WARN}" stroke-width="1.6"><title>{row.day}: cắt chiếm {(row.cut_utilization or 0) * 100:.1f}% cửa sổ</title></circle>')
    parts.append("</svg>")
    parts.append(
        f'<div class="legend"><span><i style="background:{ACCENT}"></i>Sản lượng (đôi/ngày, đã hiệu chỉnh)</span>'
        f'<span><i style="background:{WARN}"></i>Hiệu suất thời gian cắt (% cửa sổ máy chạy)</span></div>'
    )
    return "".join(parts)


def _svg_hourly(hourly):
    width, height = 560, 240
    left, right, top, bottom = 40, 12, 14, 30
    plot_w = width - left - right
    plot_h = height - top - bottom
    max_pairs = _nice_max(max(row["pairs"] for row in hourly))
    step = plot_w / 24
    bars = []
    for index, row in enumerate(hourly):
        hour = row["hour"]
        fill = ACCENT if shift_label(hour * 3600 + 1800) == DAY_SHIFT else "#7aa5b8"
        x = left + index * step + step * 0.16
        bar_w = step * 0.68
        y = top + plot_h - (row["pairs"] / max_pairs) * plot_h
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{top + plot_h - y:.1f}" rx="2" fill="{fill}" opacity=".85">'
            f'<title>{hour:02d}:00 · {row["pairs"]:,.1f} đôi · {row["pieces"]:,.0f} chi tiết · {row["cycles"]} lượt</title></rect>'
        )
        if hour % 3 == 0:
            bars.append(f'<text x="{x + bar_w / 2:.1f}" y="{height - 10}" text-anchor="middle" font-size="9.5" fill="{MUTED}">{hour:02d}</text>')
    for index in range(3):
        value = max_pairs * index / 2
        y = top + plot_h - (value / max_pairs) * plot_h
        bars.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{LINE}"/>')
        bars.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" font-size="9.5" fill="{MUTED}">{value:,.0f}</text>')
    return f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Phân bố số đôi theo giờ">' + "".join(bars) + "</svg>"


def _svg_stops(buckets):
    width, height = 560, 220
    left, right, top = 150, 70, 12
    plot_w = width - left - right
    row_h = (height - top - 8) / len(buckets)
    max_hours = max(row["hours"] for row in buckets) or 1
    parts = []
    colors = ["#15803d", "#0f6e6e", "#b45309", "#c2410c", "#b91c1c"]
    for index, row in enumerate(buckets):
        y = top + index * row_h
        bar_h = row_h * 0.52
        w = max(2.0, row["hours"] / max_hours * plot_w)
        color = colors[min(index, len(colors) - 1)]
        parts.append(f'<text x="{left - 10}" y="{y + row_h * 0.62:.1f}" text-anchor="end" font-size="10.5" fill="{INK}">{escape(row["bucket"])}</text>')
        parts.append(
            f'<rect x="{left}" y="{y + (row_h - bar_h) / 2:.1f}" width="{w:.1f}" height="{bar_h:.1f}" rx="3" fill="{color}" opacity=".8">'
            f'<title>{escape(row["bucket"])}: {row["hours"]:.1f} giờ · {row["count"]} lần</title></rect>'
        )
        parts.append(f'<text x="{left + w + 8:.1f}" y="{y + row_h * 0.62:.1f}" font-size="10.5" fill="{MUTED}">{row["hours"]:,.1f} h · {row["count"]}</text>')
    return f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Phân bố thời gian dừng">' + "".join(parts) + "</svg>"


def _svg_pareto(models, total):
    rows = sorted(models, key=lambda row: row["pairs"], reverse=True)[:10]
    if not rows:
        return ""
    width, height = 560, 330
    left, right, top, bottom = 168, 92, 12, 30
    plot_w = width - left - right
    row_h = (height - top - bottom) / len(rows)
    max_pairs = max(row["pairs"] for row in rows) or 1
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Pareto model theo sản lượng">']
    cumulative = 0.0
    for index, row in enumerate(rows):
        y = top + index * row_h
        bar_h = row_h * 0.56
        w = row["pairs"] / max_pairs * plot_w
        cumulative += row["pairs"]
        unnamed = row["model"].startswith("UNNAMED")
        color = WARN if unnamed else ACCENT
        label = escape(row["model"][:24])
        share = row["pairs"] / (total or 1) * 100
        running = cumulative / (total or 1) * 100
        parts.append(f'<text x="{left - 10}" y="{y + row_h * 0.62:.1f}" text-anchor="end" font-size="10.5" fill="{INK}">{label}</text>')
        parts.append(
            f'<rect x="{left}" y="{y + (row_h - bar_h) / 2:.1f}" width="{w:.1f}" height="{bar_h:.1f}" rx="3" fill="{color}" opacity=".82">'
            f'<title>{label}: {row["pairs"]:,.1f} đôi · {share:.1f}%</title></rect>'
        )
        parts.append(
            f'<text x="{left + w + 7:.1f}" y="{y + row_h * 0.62:.1f}" font-size="10" fill="{MUTED}">'
            f'{share:.1f}% · {running:.0f}%</text>'
        )
    parts.append("</svg>")
    parts.append(
        f'<div class="legend"><span><i style="background:{ACCENT}"></i>Top 10 model</span>'
        f'<span><i style="background:{WARN}"></i>Chưa đặt tên</span><span>% riêng · % tích lũy</span></div>'
    )
    return "".join(parts)


def _svg_shift_compare(shifts):
    rows = list(shifts)
    if not rows:
        return ""
    width, height = 560, 250
    left, right, top, bottom = 52, 14, 20, 48
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = [row.get("pairs_per_active_day") or 0 for row in rows]
    max_value = _nice_max(max(values) or 1)
    step = plot_w / len(rows)
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="So sánh số đôi mỗi ca theo ngày hoạt động">']
    for index in range(3):
        value = max_value * index / 2
        y = top + plot_h - value / max_value * plot_h
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{LINE}"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" font-size="9.5" fill="{MUTED}">{value:,.0f}</text>')
    for index, row in enumerate(rows):
        value = values[index]
        x = left + index * step + step * 0.24
        bar_w = step * 0.52
        y = top + plot_h - value / max_value * plot_h
        shift_seconds = row["active_days"] * 12 * 3600
        util = row["cut_s"] / shift_seconds * 100 if shift_seconds else 0
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{top + plot_h - y:.1f}" rx="3" fill="{ACCENT}" opacity=".85">'
            f'<title>{row["shift"]}: {value:,.1f} đôi/ca · {row["cut_s"] / 3600:.1f} h cắt · {util:.1f}% thời gian ca (12h)</title></rect>'
        )
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{y - 7:.1f}" text-anchor="middle" font-size="11" font-weight="600" fill="{INK}">{value:,.0f}</text>')
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{height - 24}" text-anchor="middle" font-size="10.5" fill="{INK}">{escape(row["shift"])}</text>')
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{height - 9}" text-anchor="middle" font-size="9.5" fill="{MUTED}">HS ca {util:.0f}%</text>')
    parts.append("</svg>")
    return "".join(parts)


_weekday_labels = {"Mon": "T2", "Tue": "T3", "Wed": "T4", "Thu": "T5", "Fri": "T6", "Sat": "T7", "Sun": "CN"}


def _svg_weekday(days):
    buckets: dict[str, list] = {}
    for day in days.values():
        buckets.setdefault(day.weekday, []).append(day)
    rows = []
    for key, items in buckets.items():
        rows.append((key, _weekday_labels.get(key, key), items))
    order = {label: index for index, label in enumerate(_weekday_labels.values())}
    rows.sort(key=lambda item: order.get(item[1], 99))
    width, height = 560, 250
    left, right, top, bottom = 52, 14, 20, 32
    plot_w = width - left - right
    plot_h = height - top - bottom
    averages = [sum(item.pairs for item in items) / len(items) for _, _, items in rows]
    max_value = _nice_max(max(averages) or 1)
    step = plot_w / len(rows)
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Số đôi trung bình theo thứ trong tuần">']
    for index in range(3):
        value = max_value * index / 2
        y = top + plot_h - value / max_value * plot_h
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{LINE}"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" font-size="9.5" fill="{MUTED}">{value:,.0f}</text>')
    for index, (_, label, items) in enumerate(rows):
        value = averages[index]
        x = left + index * step + step * 0.24
        bar_w = step * 0.52
        y = top + plot_h - value / max_value * plot_h
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{top + plot_h - y:.1f}" rx="3" fill="#2f7fa8" opacity=".85">'
            f'<title>{label}: {value:,.1f} đôi/ngày · {len(items)} ngày hoạt động</title></rect>'
        )
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{y - 6:.1f}" text-anchor="middle" font-size="10" fill="{INK}">{value:,.0f}</text>')
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{height - 10}" text-anchor="middle" font-size="10.5" fill="{MUTED}">{label}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _svg_cumulative(days):
    rows = list(days.values())
    if not rows:
        return ""
    width, height = 1120, 250
    left, right, top, bottom = 58, 58, 18, 34
    plot_w = width - left - right
    plot_h = height - top - bottom
    total = sum(row.pairs for row in rows)
    max_value = _nice_max(total or 1)
    step = plot_w / max(len(rows) - 1, 1)
    points = []
    cumulative = 0.0
    for index, row in enumerate(rows):
        cumulative += row.pairs
        points.append(f"{left + index * step:.1f},{top + plot_h - cumulative / max_value * plot_h:.1f}")
    line = " ".join(points)
    final_y = top + plot_h - total / max_value * plot_h
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Đường tích lũy số đôi theo ngày">']
    for index in range(5):
        value = max_value * index / 4
        y = top + plot_h - value / max_value * plot_h
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{LINE}"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="10" fill="{MUTED}">{value:,.0f}</text>')
    parts.append(f'<polyline points="{line}" fill="none" stroke="{ACCENT}" stroke-width="2.5"/>')
    parts.append(
        f'<line x1="{left}" y1="{final_y:.1f}" x2="{width - right}" y2="{final_y:.1f}" '
        f'stroke="{WARN}" stroke-dasharray="5 4" stroke-width="1.4"/>'
    )
    parts.append(f'<text x="{width - right + 6}" y="{final_y + 4:.1f}" font-size="10" fill="{WARN}">{total:,.0f} đôi</text>')
    last_month = None
    for index, row in enumerate(rows):
        month = row.day[:7]
        if index == 0:
            last_month = month
            continue
        if month != last_month:
            x = left + index * step
            parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + plot_h}" stroke="{MUTED}" stroke-dasharray="3 4" opacity=".6"/>')
            parts.append(f'<text x="{x + 6:.1f}" y="{top + 12}" font-size="10" fill="{MUTED}">{month}</text>')
            last_month = month
    parts.append("</svg>")
    return "".join(parts)


def _svg_hist(cycles):
    bins = [(0, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 100), (100, 130), (130, 10**9)]
    counts = [0] * len(bins)
    for cycle in cycles:
        value = cycle.effective_cut_s
        if value <= 0:
            continue
        for index, (low, high) in enumerate(bins):
            if low <= value < high:
                counts[index] += 1
                break
    width, height = 560, 220
    left, right, top, bottom = 40, 12, 14, 34
    plot_w = width - left - right
    plot_h = height - top - bottom
    max_count = max(counts) or 1
    step = plot_w / len(bins)
    parts = []
    labels = ["<40", "40", "50", "60", "70", "80", "90", "100", "130+"]
    for index, count in enumerate(counts):
        x = left + index * step + step * 0.18
        bar_w = step * 0.64
        y = top + plot_h - (count / max_count) * plot_h
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{top + plot_h - y:.1f}" rx="2" fill="{ACCENT}" opacity=".82">'
            f'<title>{labels[index]}s: {count} lượt</title></rect>'
        )
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{height - 16}" text-anchor="middle" font-size="9.5" fill="{MUTED}">{labels[index]}</text>')
        if count:
            parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{y - 4:.1f}" text-anchor="middle" font-size="9.5" fill="{MUTED}">{count}</text>')
    parts.append(f'<text x="{left}" y="{height - 2}" font-size="9.5" fill="{MUTED}">thời gian cắt mỗi lượt (giây)</text>')
    return f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Phân bố thời gian cắt mỗi lượt">' + "".join(parts) + "</svg>"


def _table(headers, rows, num_cols=None, sortable=True, row_attrs=None):
    num_cols = num_cols or set()
    head = "".join(
        f'<th class="{"num" if index in num_cols else ""}">{escape(header)}</th>' for index, header in enumerate(headers)
    )
    body = []
    for index, row in enumerate(rows):
        cells = "".join(
            f'<td class="{"num" if col in num_cols else ""}">{cell}</td>' for col, cell in enumerate(row)
        )
        attrs = row_attrs[index] if row_attrs and index < len(row_attrs) else ""
        body.append(f"<tr{attrs}>{cells}</tr>")
    cls = "sortable" if sortable else ""
    return f'<table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def _shift_badge(util):
    if util is None:
        return '<span class="pill b">n/a</span>'
    if util >= 0.55:
        return f'<span class="pill g">{util * 100:.0f}%</span>'
    if util >= 0.35:
        return f'<span class="pill w">{util * 100:.0f}%</span>'
    return f'<span class="pill b">{util * 100:.0f}%</span>'


def _clock_seconds(text: str) -> int:
    hour, minute, second = (int(part) for part in text.split(":"))
    return hour * 3600 + minute * 60 + second


def _night_overlap_seconds(gap) -> float:
    start = _clock_seconds(gap.start)
    end = _clock_seconds(gap.end)
    if end < start:
        end += 86400
    night_end = 19 * 3600 + 10 * 60 + 12 * 3600
    night_start = 19 * 3600 + 10 * 60
    return max(0.0, min(end, night_end) - max(start, night_start))


def _night_shutdown_days(days) -> int:
    count = 0
    for day in days:
        for gap in day.gaps:
            if gap.seconds >= 6 * 3600 and _night_overlap_seconds(gap) >= 6 * 3600:
                count += 1
                break
    return count


def _calendar(days):
    by_month: dict[str, dict[int, object]] = {}
    for day in days.values():
        by_month.setdefault(day.day[:7], {})[int(day.day[8:])] = day
    weekdays = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
    available_months = sorted({month[5:] for month in by_month})
    parts = [
        '<div class="calendar">',
        '<div class="cal-controls">',
        '<label>Tháng <select id="cal-month" class="cal-select"><option value="">Tất cả</option>',
        "".join(f'<option value="{number}">Tháng {int(number)}</option>' for number in available_months),
        '</select></label>',
        '<span class="cal-hint">Chọn tháng để chỉ hiện lịch tương ứng.</span>',
        '</div>',
    ]
    for month, by_day in sorted(by_month.items()):
        year, mon = (int(part) for part in month.split("-"))
        last = calendar.monthrange(year, mon)[1]
        lead = date(year, mon, 1).weekday()
        parts.append(f'<div class="cal-month" data-month="{month}"><div class="cal-title">{month}</div><div class="cal-grid">')
        parts.extend(f'<div class="cal-head">{label}</div>' for label in weekdays)
        parts.extend('<div class="cal-day empty"></div>' for _ in range(lead))
        for number in range(1, last + 1):
            day = by_day.get(number)
            if day is None:
                parts.append(f'<div class="cal-day empty"><b>{number:02d}</b><span>–</span></div>')
                continue
            util = day.cut_utilization or 0
            title = (
                f'{day.day}: {day.pieces:,.0f} chi tiết · {_pairs(day.pairs)} đôi · '
                f'{day.cut_s / 3600:.1f}h cắt · {util * 100:.0f}% cửa sổ'
            )
            parts.append(
                f'<div class="cal-day active" data-day="{day.day}" title="{escape(title)}">'
                f'<b>{number:02d}</b><span class="cal-val">{_pairs(day.pairs)} đôi</span>'
                f'<span class="cal-util">{day.cut_s / 3600:.1f}h · {util * 100:.0f}%</span></div>'
            )
        parts.extend('<div class="cal-day empty"></div>' for _ in range((7 - (lead + last) % 7) % 7))
        parts.append('</div><div class="cal-detail"></div></div>')
    parts.append('<div class="cal-empty" id="cal-empty" hidden>Không có dữ liệu cho tháng đã chọn.</div>')
    parts.append('</div>')
    return "".join(parts)


def _findings(data):
    summary = data["summary"]
    change = data["changeovers"]
    shifts = {row["shift"]: row for row in data["shifts"]}
    days = list(data["days"].values())
    total_pieces = summary["pieces"] or 1
    best = max(days, key=lambda day: day.pieces)
    full_days = [day for day in days if day.window_s >= 12 * 3600] or days
    worst = min(full_days, key=lambda day: day.pieces)
    over5 = sum(day.idle_over_5min_s for day in days)
    idle = summary["idle_hours"] * 3600 or 1
    co_ratio = (
        (change["median_changeover_s"] or 0) / (change["median_same_model_s"] or 1)
        if change["median_same_model_s"]
        else 0
    )
    day_share = shifts.get(DAY_SHIFT, {}).get("pieces", 0) / total_pieces
    night_share = shifts.get(NIGHT_SHIFT, {}).get("pieces", 0) / total_pieces
    night_days = _night_shutdown_days(days)
    night_per_day = shifts.get(NIGHT_SHIFT, {}).get("pieces_per_active_day") or 0
    day_per_day = shifts.get(DAY_SHIFT, {}).get("pieces_per_active_day") or 1
    night_shift_days = shifts.get(NIGHT_SHIFT, {}).get("active_days") or 0
    day_shift_days = shifts.get(DAY_SHIFT, {}).get("active_days") or 0
    day_pairs_per_day = shifts.get(DAY_SHIFT, {}).get("pairs_per_active_day") or 0
    night_pairs_per_day = shifts.get(NIGHT_SHIFT, {}).get("pairs_per_active_day") or 0
    items = [
        (
            "",
            f"Trong <b>{summary['active_days']} ngày sản xuất</b> ({summary['first_day']} → {summary['last_day']}), máy hoàn thành "
            f"<b>{_num(summary['pieces'])} chi tiết</b> (= <b>{_pairs(summary['pairs'])} đôi</b>) qua {_num(summary['cycles'])} lượt cắt, tiêu thụ <b>{_num(summary['feed_m'])} m</b> vật liệu.",
        ),
        (
            "warn",
            f"Thời gian cắt thuần chỉ <b>{summary['cut_hours']:.1f} h</b> trên <b>{summary['window_hours']:.1f} h</b> cửa sổ máy chạy "
            f"→ hiệu suất thời gian cắt <b>{_pct(summary['cut_utilization'])}</b>; tức <b>{_pct(1 - (summary['cut_utilization'] or 0))}</b> thời gian máy không cắt.",
        ),
        (
            "",
            f"Năng lực cắt thuần: <b>{_num(summary['pieces_per_cut_hour'])} chi tiết/giờ cắt</b> (trung vị {_num(summary['median_cycle_s'])}s/lượt, "
            f"{_num(summary['avg_pieces_per_cycle'], 2)} chi tiết/lượt). Tính theo giờ máy chạy chỉ còn <b>{_num(summary['pieces_per_window_hour'])} chi tiết/giờ</b>.",
        ),
        (
            "warn",
            f"Trong tổng <b>{summary['idle_hours']:.1f} h</b> dừng, các lần dừng ≥5 phút chiếm <b>{over5 / 3600:.1f} h</b> "
            f"({over5 / idle:.0%} thời gian dừng) — vùng cải tiến lớn nhất, không phải thao tác nạp liệu.",
        ),
        (
            "warn" if night_per_day >= day_per_day else "bad",
            f"<b>{night_days} ngày</b> máy dừng liền ≥6 giờ bao trùm khung 19:10–07:10 (ca đêm); ca đêm đóng góp <b>{_pct(night_share, 0)}</b> sản lượng "
            f"({_num(night_per_day)} chi tiết / {_pairs(night_pairs_per_day)} đôi/ca, bằng {night_per_day / day_per_day * 100:.0f}% ca ngày) "
            f"và chạy ít hơn {day_shift_days - night_shift_days} ca so với ca ngày. "
            + (
                "Nhịp/ca không thua; vấn đề là số ca đêm được chạy."
                if night_per_day >= day_per_day
                else "Đây là tổn thất năng lực có hệ thống."
            ),
        ),
        (
            "",
            f"Có <b>{change['changeover_count']} lần đổi model</b> (dừng &lt;60 phút) với trung vị <b>{_mins(change['median_changeover_s'])}</b>; "
            f"nạp liệu cùng model chỉ {_dur(change['median_same_model_s'])} → đổi model tốn gấp <b>{co_ratio:.0f}×</b>.",
        ),
        (
            "bad",
            f"<b>{_pct(summary['unnamed_pct'] / 100)}</b> sản lượng (<b>{_num(summary['unnamed_pieces'])} chi tiết</b>) mang tên model &quot;Chưa đặt tên&quot; "
            f"→ không thể đối chiếu với lệnh sản xuất / MES.",
        ),
        (
            "",
            f"Chia theo ca: ngày (07:10–19:10) <b>{_pct(day_share, 0)}</b>, đêm (19:10–07:10) <b>{_pct(night_share, 0)}</b> sản lượng.",
        ),
        (
            "",
            f"Theo đơn vị đôi (ngày SX &gt;{summary['pair_threshold']} đôi → chi tiết ÷ 4, ngược lại ÷2): ca ngày <b>{_pairs(day_pairs_per_day)} đôi/ca</b>, ca đêm <b>{_pairs(night_pairs_per_day)} đôi/ca</b> "
            f"(bình quân ngày hoạt động). Ở nhịp hiện tại {_pairs(summary['pairs_per_cut_hour'])} đôi/giờ cắt "
            f"→ 12 giờ cắt liên tục đạt ~<b>{_pairs(summary['pairs_per_cut_hour'] * 12, 0)} đôi</b>; thực tế cả ngày chỉ {_pairs(summary['pairs_per_active_day'])} đôi do dừng máy.",
        ),
        (
            "",
            f"Ngày sản lượng cao nhất <b>{best.day}</b> đạt {_num(best.pieces)} chi tiết ({_num(best.pieces_per_window_hour)} chi tiết/giờ cửa sổ); "
            f"ngày yếu nhất trong các ngày chạy ≥12 giờ là <b>{worst.day}</b> với {_num(worst.pieces)} chi tiết.",
        ),
    ]
    return "".join(
        f'<li class="{tone}">{text}</li>' for tone, text in items
    )


DAY_DRILL_JS = """
const DAY_HOURS = __DAY_HOURS__;
function escText(value) {
  return String(value).replace(/[&<>"]/g, function(ch) {
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch];
  });
}
function modelCell(models) {
  if (!models || !models.length) return '–';
  return models.map(function(m) {
    return escText(m.model) + ' <span style="color:#8792a0">(' + m.cycles + ' lượt)</span>';
  }).join('<br>');
}
function hourChart(day, rows) {
  if (!rows.length) return '';
  var W = 740, H = 150, L = 34, R = 10, T = 12, B = 26;
  var max = Math.max.apply(null, rows.map(function(r) { return r.pairs; })) || 1;
  var step = (W - L - R) / rows.length;
  var s = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Sản lượng đôi theo giờ — ' + day + '">';
  s += '<line x1="' + L + '" y1="' + (H - B) + '" x2="' + (W - R) + '" y2="' + (H - B) + '" stroke="#d9e2e6"/>';
  rows.forEach(function(r, i) {
    var h = (r.pairs / max) * (H - T - B);
    var x = L + i * step + step * 0.16, w = step * 0.68, y = H - B - h;
    var fill = (r.hour >= 19 || r.hour < 7) ? '#7aa5b8' : '#0f6e6e';
    s += '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + w.toFixed(1) +
      '" height="' + h.toFixed(1) + '" rx="2" fill="' + fill + '" opacity=".85"><title>' +
      String(r.hour).padStart(2, '0') + ':00 · ' + r.pairs.toFixed(1) + ' đôi · ' + r.cut_h.toFixed(2) + 'h cắt</title></rect>';
    if (r.hour % 3 === 0) s += '<text x="' + (x + w / 2).toFixed(1) + '" y="' + (H - 8) +
      '" text-anchor="middle" font-size="9" fill="#8792a0">' + String(r.hour).padStart(2, '0') + '</text>';
  });
  s += '<text x="' + L + '" y="10" font-size="9.5" fill="#8792a0">đôi/giờ · cao nhất ' + max.toFixed(1) + '</text></svg>';
  return s;
}
function dayDetail(day) {
  var rows = DAY_HOURS[day] || [];
  if (!rows.length) return '<div class="hour-box"><b>Chi tiết giờ làm việc — ' + day + '</b>Không có dữ liệu giờ.</div>';
  var html = '<div class="hour-box"><b>Chi tiết giờ làm việc — ' + day + '</b>' + hourChart(day, rows) +
    '<table><thead><tr><th>Giờ</th><th>Mã hàng</th><th>Lượt cắt</th><th>Chi tiết</th><th>Đôi</th><th>Giờ cắt</th>' +
    '<th>Phút có lượt cắt</th><th>Lượt đầu → cuối</th><th>Đôi/giờ cắt</th></tr></thead><tbody>';
  rows.forEach(function(r) {
    html += '<tr><td><b>' + String(r.hour).padStart(2, '0') + ':00</b></td>' +
      '<td style="font-size:11.5px;max-width:260px">' + modelCell(r.models) + '</td>' +
      '<td>' + r.cycles.toLocaleString() + '</td><td>' + r.pieces.toLocaleString() + '</td>' +
      '<td>' + r.pairs.toFixed(1) + '</td>' +
      '<td>' + r.cut_h.toFixed(2) + '</td><td>' + r.window_m.toFixed(1) + '</td>' +
      '<td>' + r.first + ' → ' + r.last + '</td><td>' + (r.cut_h > 0 ? (r.pairs / r.cut_h).toFixed(1) : '–') + '</td></tr>';
  });
  return html + '</tbody></table></div>';
}
document.querySelectorAll('tr[data-day]').forEach(function(row) {
  row.addEventListener('click', function() {
    var next = row.nextElementSibling;
    if (next && next.classList.contains('hour-detail')) {
      next.remove(); row.classList.remove('open'); return;
    }
    document.querySelectorAll('tr.hour-detail').forEach(function(el) { el.remove() });
    document.querySelectorAll('tr.clickable.open').forEach(function(el) { el.classList.remove('open') });
    var detail = document.createElement('tr');
    detail.className = 'hour-detail';
    var cell = document.createElement('td');
    cell.colSpan = 10;
    cell.innerHTML = dayDetail(row.dataset.day);
    detail.appendChild(cell);
    row.parentNode.insertBefore(detail, row.nextSibling);
    row.classList.add('open');
  });
});
document.querySelectorAll('.cal-day[data-day]').forEach(function(cell) {
  cell.addEventListener('click', function() {
    var wrap = cell.closest('.cal-month');
    var detail = wrap ? wrap.querySelector('.cal-detail') : null;
    if (!detail) return;
    if (cell.classList.contains('open')) {
      detail.innerHTML = ''; cell.classList.remove('open'); return;
    }
    document.querySelectorAll('.cal-day.open').forEach(function(el) { el.classList.remove('open') });
    document.querySelectorAll('.cal-detail').forEach(function(el) { el.innerHTML = '' });
    detail.innerHTML = dayDetail(cell.dataset.day);
    cell.classList.add('open');
  });
});
function applyCalendarFilter() {
  var month = document.getElementById('cal-month').value;
  var shown = 0;
  document.querySelectorAll('.cal-month').forEach(function(block) {
    var show = !month || block.dataset.month.slice(5) === month;
    block.style.display = show ? '' : 'none';
    if (show) shown++;
  });
  document.getElementById('cal-empty').hidden = shown > 0;
  document.querySelectorAll('.cal-detail').forEach(function(el) { el.innerHTML = '' });
  document.querySelectorAll('.cal-day.open').forEach(function(el) { el.classList.remove('open') });
}
document.getElementById('cal-month').addEventListener('change', applyCalendarFilter);
"""


def render_html(data: dict, machine: str = "EM_06") -> str:
    summary = data["summary"]
    change = data["changeovers"]
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    missing = ", ".join(summary.get("missing_days", [])) or "không có"
    filtered = f"{summary.get('start_date') or 'toàn bộ'} → {summary.get('end_date') or 'cuối dữ liệu'}"

    kpis = "".join([
        _kpi("Tổng chi tiết", _num(summary["pieces"]), f"{_num(summary['cycles'])} lượt cắt", "accent"),
        _kpi("Tổng đôi", _pairs(summary["pairs"]), f"ngày SX >{summary['pair_threshold']} đôi → chi tiết ÷ 4", "accent"),
        _kpi("Ngày sản xuất", f"{summary['active_days']}/{summary['calendar_days']}", f"{len(summary.get('missing_days', []))} ngày không chạy", ""),
        _kpi("Giờ cắt thuần", f"{summary['cut_hours']:.1f} h", f"cửa sổ {summary['window_hours']:.1f} h", ""),
        _kpi("Hiệu suất thời gian cắt", _pct(summary["cut_utilization"]), "cut / window", _tone(summary["cut_utilization"], 0.55, 0.35)),
        _kpi("Chi tiết / giờ cắt", _num(summary["pieces_per_cut_hour"]), "năng lực cắt", ""),
        _kpi("Đôi / giờ cắt", _pairs(summary["pairs_per_cut_hour"]), f"12h cắt liên tục ~ {_pairs(summary['pairs_per_cut_hour'] * 12, 0)} đôi", ""),
        _kpi("Chi tiết / giờ máy chạy", _num(summary["pieces_per_window_hour"]), "gồm cả thời gian dừng", ""),
        _kpi("Chi tiết / ngày", _num(summary["pieces_per_active_day"]), "bình quân ngày hoạt động", ""),
        _kpi("Đôi / ngày", _pairs(summary["pairs_per_active_day"]), "bình quân ngày hoạt động", ""),
        _kpi("Vật liệu / chi tiết", f"{_num(summary['mm_per_piece'], 1)} mm", f"tổng {_num(summary['feed_m'])} m", ""),
    ])

    daily_rows = []
    for day in data["days"].values():
        util = day.cut_utilization or 0
        daily_rows.append([
            f"<b>{day.day}</b>",
            day.weekday,
            day.first,
            day.last,
            _num(day.cycles),
            _num(day.pieces),
            _pairs(day.pairs),
            f"{day.cut_s / 3600:.2f}",
            f"{day.window_s / 3600:.2f}",
            _shift_badge(util),
            _num(day.pieces_per_cut_hour),
            _pairs(day.pairs_per_cut_hour),
            _num(day.pieces_per_window_hour),
            _num(day.pieces_per_cycle, 2),
            _num(day.avg_cycle_s),
            _num(day.feed_mm / 1000, 1),
            _num(day.mm_per_piece, 1),
            _dur(day.biggest_gap.seconds) if day.biggest_gap else "–",
        ])

    cut_rows = []
    month_name = None
    month_acc = None

    def _cut_subtotal(label: str, acc: dict) -> list[str]:
        hours = acc["cut_s"] / 3600
        util = acc["cut_s"] / acc["window_s"] if acc["window_s"] else 0
        return [
            f"<b>{label}</b>",
            "",
            _num(acc["days"]),
            _num(acc["cycles"]),
            _num(acc["pieces"]),
            _pairs(acc["pairs"]),
            f"<b>{hours:.2f}</b>",
            f"<b>{acc['window_s'] / 3600:.2f}</b>",
            _shift_badge(util),
            _num(acc["pieces"] / hours) if hours else "0",
        ]

    for day in data["days"].values():
        month = day.day[:7]
        if month != month_name:
            if month_acc is not None:
                cut_rows.append(_cut_subtotal(f"Tổng tháng {month_name}", month_acc))
            month_name = month
            month_acc = {"days": 0, "cycles": 0, "pieces": 0, "pairs": 0, "cut_s": 0.0, "window_s": 0.0}
        month_acc["days"] += 1
        month_acc["cycles"] += day.cycles
        month_acc["pieces"] += day.pieces
        month_acc["pairs"] += day.pairs
        month_acc["cut_s"] += day.cut_s
        month_acc["window_s"] += day.window_s
        hours = day.cut_s / 3600
        cut_rows.append([
            f"<b>{day.day}</b>",
            day.weekday,
            "",
            _num(day.cycles),
            _num(day.pieces),
            _pairs(day.pairs),
            f"{hours:.2f}",
            f"{day.window_s / 3600:.2f}",
            _shift_badge(day.cut_utilization or 0),
            _num(day.pieces_per_cut_hour),
        ])
    if month_acc is not None:
        cut_rows.append(_cut_subtotal(f"Tổng tháng {month_name}", month_acc))
    cut_rows.append(_cut_subtotal("Tổng kỳ", {
        "days": summary["active_days"], "cycles": summary["cycles"], "pieces": summary["pieces"],
        "pairs": summary["pairs"],
        "cut_s": summary["cut_hours"] * 3600, "window_s": summary["window_hours"] * 3600,
    }))
    cut_attrs = []
    for row in cut_rows:
        label = str(row[0]).replace("<b>", "").replace("</b>", "")
        if label.startswith("Tổng"):
            cut_attrs.append(' class="cut-subtotal"')
        else:
            cut_attrs.append(f' class="clickable" data-day="{label}"')
    daily_hours_json = json.dumps(
        {
            day: [
                {
                    "hour": row["hour"],
                    "cycles": row["cycles"],
                    "pieces": round(row["pieces"]),
                    "pairs": round(row["pairs"], 1),
                    "cut_h": round(row["cut_s"] / 3600, 2),
                    "window_m": round(row["window_s"] / 60, 1),
                    "first": row["first"],
                    "last": row["last"],
                    "models": row["models"],
                }
                for row in rows
            ]
            for day, rows in data["daily_hours"].items()
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

    model_rows = []
    for index, row in enumerate(data["models"]):
        if index < 15:
            model_rows.append([
                escape(row["model"]),
                _num(row["cycles"]),
                _num(row["pieces"]),
                _pairs(row["pairs"]),
                f"{row['share_pct']:.1f}%",
                _num(row["pieces_per_cycle"], 2),
                _num(row["cut_s"] / 3600, 1),
                _num(row["feed_m"], 1),
                _num(row["mm_per_piece"], 1),
            ])
        elif index == 15:
            rest = data["models"][15:]
            pieces = sum(item["pieces"] for item in rest)
            model_rows.append([
                f"{len(rest)} model còn lại",
                _num(sum(item["cycles"] for item in rest)),
                _num(pieces),
                _pairs(sum(item["pairs"] for item in rest)),
                f"{pieces / (summary['pieces'] or 1) * 100:.1f}%",
                _num(pieces / max(sum(item["cycles"] for item in rest), 1), 2),
                _num(sum(item["cut_s"] for item in rest) / 3600, 1),
                _num(sum(item["feed_m"] for item in rest), 1),
                _num(sum(item["feed_m"] for item in rest) * 1000 / pieces if pieces else 0, 1),
            ])

    hourly_rows = [
        [
            f"{row['hour']:02d}:00", _num(row["cycles"]), _num(row["pieces"]), _pairs(row["pairs"]),
            f"{row['cut_s'] / 3600:.2f}", _num(row["pieces_per_cut_hour"]), _pairs(row["pairs_per_cut_hour"]),
        ]
        for row in data["hourly"]
    ]

    shift_rows = []
    for row in data["shifts"]:
        shift_rows.append([
            f"<b>{row['shift']}</b>",
            _num(row["active_days"]),
            _num(row["cycles"]),
            _num(row["pieces"]),
            _pairs(row["pairs"]),
            f"{row['pieces'] / (summary['pieces'] or 1) * 100:.1f}%",
            f"{row['cut_s'] / 3600:.1f}",
            _num(row["pieces_per_active_day"]),
            _pairs(row["pairs_per_active_day"]),
            _num(row["pieces_per_cut_hour"]),
            _pairs(row["pairs_per_cut_hour"]),
        ])

    gap_rows = [
        [
            escape(row["bucket"]),
            _num(row["count"]),
            f"{row['hours']:.1f}",
            f"{row['hours'] / (summary['idle_hours'] or 1) * 100:.1f}%",
            _num(row["changeovers"]),
        ]
        for row in data["gap_buckets"]
    ]

    top_gap_rows = []
    for gap in data["top_gaps"]:
        minutes = gap.seconds / 60
        pill = '<span class="pill w">đổi model</span>' if gap.changeover else '<span class="pill g">cùng model</span>'
        top_gap_rows.append([
            gap.day,
            f"{gap.start} → {gap.end}",
            f"{minutes:,.0f}",
            pill,
            escape(gap.prev_model[:30]),
            escape(gap.next_model[:30]),
        ])

    weekly_rows = [
        [
            row["week"],
            _num(row["active_days"]),
            _num(row["pieces"]),
            _pairs(row["pairs"]),
            f"{row['cut_hours']:.1f}",
            _shift_badge(row["cut_utilization"]),
            _num(row["pieces_per_cut_hour"]),
        ]
        for row in data["weekly"]
    ]

    flags = summary["data_flags"]
    flag_rows = [
        ["UNNAMED_MODEL", _num(flags.get("UNNAMED_MODEL", 0)), "Tên model = &quot;Chưa đặt tên&quot; → gộp vào UNNAMED"],
        ["NEGATIVE_CUT_TIME", _num(flags.get("NEGATIVE_CUT_TIME", 0)), "Quay đồng hồ qua 00:00 (WorkTime &lt; 0) → chuẩn hóa thành WorkTime + 86400"],
        ["LONG_CUT", _num(flags.get("LONG_CUT", 0)), "WorkTime &gt; 10 phút → giữ nguyên, coi là model lớn/phức tạp"],
        ["ZERO_FEED", _num(flags.get("ZERO_FEED", 0)), "FeedLength = 0 → tổng vật liệu bị hạ thấp"],
        ["NO_PART_DETAIL", _num(flags.get("NO_PART_DETAIL", 0)), "Detail JSON rỗng → số chi tiết chỉ lấy từ WorkCount"],
    ]

    potential_hour = summary["pieces_per_cut_hour"] or 0
    night_share = next((row["pieces"] for row in data["shifts"] if row["shift"] == NIGHT_SHIFT), 0.0) / (summary["pieces"] or 1)
    top_night = sum(1 for gap in data["top_gaps"] if _night_overlap_seconds(gap) > 0)
    return f"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Báo cáo năng suất {escape(machine)} · {summary['first_day']} → {summary['last_day']}</title>
<style>{CSS}</style></head><body><div class="wrap">
<header class="top">
  <h1>Báo cáo năng suất máy cắt · {escape(machine)}</h1>
  <div class="sub">Phân tích WorkLog (file .dat / .opr) — sản lượng, thời gian cắt, tổn thất thời gian và cơ cấu model</div>
  <div class="meta">
    <span>Kỳ dữ liệu: <b>{summary['first_day']} → {summary['last_day']}</b></span>
    <span>Lọc: <b>{escape(filtered)}</b></span>
    <span>Ngày hoạt động: <b>{summary['active_days']}/{summary['calendar_days']}</b></span>
    <span>Ngày không chạy: <b>{escape(missing)}</b></span>
    <span>Nguồn: <b>{escape(summary['worklog'])}</b></span>
    <span>Tạo lúc: <b>{generated}</b></span>
  </div>
</header>

<div class="kpis">{kpis}</div>

<section>
  <h2>Phát hiện chính <span class="tag">executive summary</span></h2>
  <p class="note">Các số liệu dưới đây tính trực tiếp từ 100% bản ghi WorkLog; định nghĩa metric ở mục Phương pháp.</p>
  <ul class="findings">{_findings(data)}</ul>
</section>

<section>
  <h2>Sản lượng &amp; hiệu suất theo ngày</h2>
  <p class="note">Cột = sản lượng; đường = tỷ lệ thời gian cắt trên cửa sổ máy chạy. Dưới đây là <b>lịch sản xuất</b>: ô trống = không có lượt cắt; <b>nhấn vào ô có ngày</b> để xem biểu đồ và bảng chi tiết theo giờ của ngày đó.</p>
  {_svg_daily(data['days'])}
  <div style="margin-top:18px">{_calendar(data['days'])}</div>
</section>

<section>
  <h2>Đường tích lũy sản lượng <span class="tag">xu hướng</span></h2>
  <p class="note">Tổng đôi tích lũy theo ngày hoạt động; đường nét đứt là mức cuối kỳ, vạch dọc phân tháng. Độ dốc phẳng = ngày dừng hoặc sản lượng thấp.</p>
  {_svg_cumulative(data['days'])}
</section>

<section>
  <h2>Chi tiết theo ngày <span class="tag">bảng gốc</span></h2>
  <p class="note">Nhấn tiêu đề cột để sắp xếp. “Cửa sổ” = từ bắt đầu lượt cắt đầu tiên đến kết thúc lượt cuối trong ngày.</p>
  <div class="scroll">{_table(
        ["Ngày", "Thứ", "Lượt đầu", "Lượt cuối", "Lượt cắt", "Chi tiết", "Đôi", "Giờ cắt", "Giờ cửa sổ", "HS thời gian", "CT/giờ cắt", "Đôi/giờ cắt", "CT/giờ cửa sổ", "CT/lượt", "T.gian cắt (s)", "Vật liệu (m)", "mm/CT", "Dừng lớn nhất"],
        daily_rows,
        num_cols={2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17},
    )}</div>
</section>

<section>
  <h2>Giờ cắt theo ngày <span class="tag">thời gian</span></h2>
  <p class="note">Giờ cắt = tổng WorkTime các lượt cắt trong ngày; giờ cửa sổ = từ lượt đầu đến lượt cuối. <b>Nhấn vào một ngày</b> để mở bảng chi tiết theo từng giờ. Dòng in đậm là tổng theo tháng và toàn kỳ.</p>
  <div class="scroll">{_table(
        ["Ngày", "Thứ", "Ngày chạy", "Lượt cắt", "Chi tiết", "Đôi", "Giờ cắt", "Giờ cửa sổ", "Hiệu suất", "CT/giờ cắt"],
        cut_rows,
        num_cols={2, 3, 4, 5, 6, 7, 9},
        row_attrs=cut_attrs,
    )}</div>
</section>

<section>
  <h2>Cơ cấu tổn thất thời gian</h2>
  <p class="note">Phân rã {summary['idle_hours']:.1f} giờ dừng trong cửa sổ máy chạy. Dừng &lt;1 phút là nạp/tháo liệu giữa hai lượt.</p>
  <div class="grid2">
    <div>{_svg_stops(data['gap_buckets'])}</div>
    <div>
      {_table(["Nhóm dừng", "Số lần", "Giờ", "% dừng", "Đổi model"], gap_rows, num_cols={1, 2, 3, 4}, sortable=False)}
      <div class="defs" style="margin-top:14px">
        <b>Đổi model:</b> trung vị <b>{_mins(change['median_changeover_s'])}</b> ({change['changeover_count']} lần, {change['changeover_hours']:.1f} h).<br>
        <b>Cùng model:</b> trung vị <b>{_dur(change['median_same_model_s'])}</b> ({change['same_model_count']:,} lần, {change['same_model_hours']:.1f} h).
      </div>
    </div>
  </div>
</section>

<section>
  <h2>Phân bố theo giờ &amp; ca</h2>
  <p class="note">Sản lượng theo giờ trong ngày (màu đậm = ca ngày 07:10–19:10, nhạt = ca đêm 19:10–07:10).</p>
  <div class="grid3">
    <div>{_svg_hourly(data['hourly'])}{_svg_hist(data['cycles'])}</div>
    <div>
      {_table(["Ca", "Ngày HĐ", "Lượt", "Chi tiết", "Đôi", "Tỷ trọng", "Giờ cắt", "CT/ca", "Đôi/ca", "CT/giờ cắt", "Đôi/giờ cắt"], shift_rows, num_cols={1, 2, 3, 4, 5, 6, 7, 8, 9, 10}, sortable=False)}
      <div class="scroll" style="margin-top:14px;max-height:260px">{_table(["Giờ", "Lượt", "Chi tiết", "Đôi", "Giờ cắt", "CT/giờ cắt", "Đôi/giờ cắt"], hourly_rows, num_cols={1, 2, 3, 4, 5, 6})}</div>
    </div>
  </div>
</section>

<section>
  <h2>So sánh ca &amp; ngày trong tuần</h2>
  <p class="note">Trái: số đôi bình quân cho mỗi ngày ca hoạt động (HS ca = giờ cắt / 12h × số ngày). Phải: số đôi bình quân theo thứ, chỉ tính ngày có lượt cắt.</p>
  <div class="grid2">
    <div>{_svg_shift_compare(data['shifts'])}</div>
    <div>{_svg_weekday(data['days'])}</div>
  </div>
</section>

<section>
  <h2>Cơ cấu model <span class="tag">top 15</span></h2>
  <p class="note">{summary['distinct_models']} model sau chuẩn hoá (từ {summary['distinct_models_raw']} tên thô). Nhóm UNNAMED chiếm {_pct(summary['unnamed_pct'] / 100)} sản lượng.</p>
  <div class="scroll">{_table(
        ["Model", "Lượt", "Chi tiết", "Đôi", "Tỷ trọng", "CT/lượt", "Giờ cắt", "Vật liệu (m)", "mm/CT"],
        model_rows,
        num_cols={1, 2, 3, 4, 5, 6, 7, 8},
    )}</div>
  <div style="margin-top:14px">{_svg_pareto(data['models'], summary['pieces'])}</div>
</section>

<section>
  <h2>Top 15 lần dừng dài nhất</h2>
  <p class="note">{top_night}/{len(data['top_gaps'])} lần dừng dài nhất chạm khung 19:10–07:10 (ca đêm). Dừng &gt;60 phút chủ yếu là nghỉ ca / máy tắt; cần mã lý do dừng để phân loại chính xác.</p>
  <div class="scroll">{_table(["Ngày", "Khoảng dừng", "Phút", "Loại", "Model trước", "Model sau"], top_gap_rows, num_cols={2}, sortable=False)}</div>
</section>

<section>
  <h2>Theo tuần</h2>
  <div class="scroll" style="max-height:none">{_table(["Tuần ISO", "Ngày HĐ", "Chi tiết", "Đôi", "Giờ cắt", "HS thời gian", "CT/giờ cắt"], weekly_rows, num_cols={1, 2, 3, 4, 5, 6}, sortable=False)}</div>
</section>

<section>
  <h2>Khuyến nghị ưu tiên</h2>
  <ul class="findings">
    <li><b>1. Cắt vào giờ dừng ≥5 phút trước.</b> Đây là {sum(day.idle_over_5min_s for day in data['days'].values()) / 3600:.0f} h — gấp ~{sum(day.idle_over_5min_s for day in data['days'].values()) / 3600 / (summary['cut_hours'] or 1):.1f}× giờ cắt. Chỉ cần thu hồi 1 giờ cắt/ngày là thêm ~{_num(potential_hour)} chi tiết (~{_pairs(summary["pairs_per_cut_hour"])} đôi)/ngày (~{potential_hour / (summary['pieces_per_active_day'] or 1) * 100:.0f}% sản lượng ngày).</li>
    <li><b>2. Giảm thời gian nạp liệu giữa lượt.</b> Trung vị {_dur(change['median_same_model_s'])} cho mỗi lượt cắt {_num(summary['median_cycle_s'])}s → trong lúc chạy liên tục máy chỉ cắt ~50% thời gian. Chuẩn hoá thao tác nạp, chuẩn bị sẵn bó liệu, hoặc cắt gộp nhiều lớp.</li>
    <li><b>3. Rút ngắn đổi model.</b> Trung vị {_mins(change['median_changeover_s'])}/lần × {change['changeover_count']} lần = {change['changeover_hours']:.0f} h. Áp dụng SMED: chuẩn bị file .plt, thông số trước khi dừng máy; gom lệnh cùng model.</li>
    <li><b>4. Khôi phục năng lực ca đêm (19:10–07:10).</b> {_night_shutdown_days(list(data['days'].values()))} ngày máy dừng ≥6 giờ trong khung ca đêm; ca đêm chỉ {_pct(night_share, 0)} sản lượng. Điều tra lịch ca / thiếu liệu / thiếu người vận hành.</li>
    <li><b>5. Bắt buộc nhập tên model.</b> {_pct(summary['unnamed_pct'] / 100)} sản lượng không truy xuất được. Đặt tên theo quy ước (mã lệnh sản xuất) và chặn cắt khi chưa đặt tên.</li>
    <li><b>6. Sửa lỗi dữ liệu gốc.</b> {flags.get('NEGATIVE_CUT_TIME', 0)} lượt WorkTime âm (lỗi đồng hồ), {flags.get('ZERO_FEED', 0)} lượt FeedLength = 0, {flags.get('NO_PART_DETAIL', 0)} lượt thiếu Detail → làm sai lệch giờ cắt và vật liệu.</li>
  </ul>
</section>

<section>
  <h2>Phương pháp &amp; chất lượng dữ liệu</h2>
  <div class="grid2">
    <div class="defs">
      <b>Đơn vị phân tích:</b> 1 bản ghi trong file .dat = 1 lượt cắt hoàn tất. RecordTime là thời điểm <i>kết thúc</i> lượt cắt; thời điểm bắt đầu = RecordTime − WorkTime (WorkTime âm được cộng 86400 giây).<br>
      <b>Chi tiết (pieces):</b> trường WorkCount — tổng số chi tiết của lượt, đối chiếu với tổng Detail JSON.<br>
      <b>Đôi:</b> tính theo ngày SX (07:10→07:10) — nếu chi tiết/2 &gt; {summary['pair_threshold']} thì lấy chi tiết ÷ 4, ngược lại chi tiết ÷ 2; tổng đôi là tổng các ngày SX.<br>
      <b>Ca làm:</b> ngày 07:10–19:10; đêm 19:10–07:10 hôm sau — lượt sau 00:00 được gộp vào ca đêm của ngày trước.<br>
      <b>Giờ cắt:</b> tổng WorkTime (giây); giá trị âm được chuẩn hóa thành WorkTime + 86400 để phản ánh lượt vắt qua 00:00.<br>
      <b>Cửa sổ máy chạy:</b> từ bắt đầu lượt đầu đến kết thúc lượt cuối trong ngày. Không tính thời gian nghỉ qua đêm giữa các ngày.<br>
      <b>Dừng (gap):</b> thời gian từ kết thúc lượt trước đến bắt đầu lượt sau.<br>
      <b>HS thời gian cắt:</b> giờ cắt / giờ cửa sổ.<br>
      <b>Đổi model:</b> gap &lt;60 phút mà model thay đổi (loại gap nghỉ ca &gt;60 phút).<br>
      <b>Chuẩn hoá model:</b> gộp theo chữ hoa/khoảng trắng; hai biến thể &quot;Chưa đặt tên&quot; (lỗi mã hoá GBK/UTF-8) gộp thành UNNAMED.<br>
      <b>Giải mã:</b> từng trường được giải mã UTF-8 trước, fallback GB18030 — xử lý việc một số tên model bị lưu UTF-8 lẫn GBK.
    </div>
    <div>
      {_table(["Cờ dữ liệu", "Bản ghi", "Xử lý"], flag_rows, num_cols={1}, sortable=False)}
      <div class="defs" style="margin-top:14px">
        <span class="tagbad">Hạn chế:</span> WorkLog không có số lượng hàng lỗi (bad) nên <b>không thể tính Quality factor và OEE đầy đủ</b>; báo cáo này đo hiệu suất thời gian và năng suất, không đo chất lượng.<br>
        Không có timestamp đầy đủ (chỉ giờ trong ngày + tên file ngày) nên lượt vắt qua nửa đêm được suy từ tên file, giờ RecordTime và WorkTime.
      </div>
    </div>
  </div>
</section>

<footer>Báo cáo sinh tự động từ WorkLog · {escape(machine)} · {generated} · worklog_analysis</footer>
</div>
<script>
document.querySelectorAll('table.sortable').forEach(function(table){{
  table.querySelectorAll('th').forEach(function(th, index){{
    th.style.cursor='pointer';
    th.addEventListener('click', function(){{
      var rows=Array.from(table.tBodies[0].rows);
      var asc=th.dataset.asc!=='1'; th.dataset.asc=asc?'1':'0';
      rows.sort(function(a,b){{
        var x=a.cells[index].innerText.replace(/[^0-9.\\-]/g,''), y=b.cells[index].innerText.replace(/[^0-9.\\-]/g,'');
        var nx=parseFloat(x), ny=parseFloat(y);
        if(!isNaN(nx)&&!isNaN(ny)) return asc?nx-ny:ny-nx;
        return asc?a.cells[index].innerText.localeCompare(b.cells[index].innerText):b.cells[index].innerText.localeCompare(a.cells[index].innerText);
      }});
      rows.forEach(function(r){{table.tBodies[0].appendChild(r)}});
    }});
  }});
}});
{DAY_DRILL_JS.replace("__DAY_HOURS__", daily_hours_json)}
</script>
</body></html>"""
