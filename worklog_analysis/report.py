from __future__ import annotations

import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .analyzer import (
    CHANGEOVER_MAX_S,
    DayStats,
    NoWorklogRecordsError,
    analyze,
    machine_date_range,
    pair_threshold,
    shift_label,
)
from .html_report import render_html

MACHINE = "EM_06"


def _missing_days(days: dict[str, DayStats]) -> list[str]:
    if not days:
        return []
    first = date.fromisoformat(min(days))
    last = date.fromisoformat(max(days))
    missing = []
    cursor = first
    while cursor <= last:
        if cursor.isoformat() not in days:
            missing.append(cursor.isoformat())
        cursor += timedelta(days=1)
    return missing


def _enrich(data: dict) -> dict:
    summary = data["summary"]
    summary["missing_days"] = _missing_days(data["days"])
    for key in ("pairs", "pairs_per_cut_hour", "pairs_per_window_hour", "pairs_per_active_day"):
        summary[key] = round(summary[key] or 0, 1)
    return data


def render_report_html(
    worklog_dir: Path,
    machine: str = MACHINE,
    start_date: str | None = None,
    end_date: str | None = None,
) -> str:
    default_start, default_end = machine_date_range(machine)
    data = _enrich(
        analyze(
            worklog_dir,
            pair_threshold(machine),
            start_date or default_start,
            end_date or default_end,
        )
    )
    return render_html(data, machine)


def _num(value: float | None, digits: int = 1) -> float | None:
    return round(value, digits) if value is not None else None


def _shift_payload(rows: list[dict]) -> list[dict]:
    return [
        {
            "shift": row["shift"],
            "active_days": row["active_days"],
            "cycles": row["cycles"],
            "pieces": round(row["pieces"]),
            "pairs": round(row["pairs"], 1),
            "cut_h": round(row["cut_s"] / 3600, 1),
            "pcs_per_day": _num(row["pieces_per_active_day"]),
            "pairs_per_day": _num(row["pairs_per_active_day"]),
        }
        for row in rows
    ]


def _daily_shift_payload(rows_by_day: dict[str, list[dict]]) -> dict[str, list[dict]]:
    return {
        day: [
            {
                "shift": row["shift"],
                "first": row["first"],
                "last": row["last"],
                "cycles": row["cycles"],
                "pieces": round(row["pieces"]),
                "layers": row.get("layers", []),
                "pairs": round(row["pairs"], 1),
                "cut_h": round(row["cut_s"] / 3600, 2),
                "cut_util_pct": _num((row["cut_utilization"] or 0) * 100),
                "pairs_per_cut_h": _num(row["pairs_per_cut_hour"]),
            }
            for row in rows
        ]
        for day, rows in rows_by_day.items()
    }


def empty_report_data(machine: str = MACHINE, window: str | None = None) -> dict:
    return {
        "machine": {"id": machine, "pair_threshold": pair_threshold(machine)},
        "period": {
            "start": None,
            "end": None,
            "window": window or "full",
            "first_day": None,
            "last_day": None,
            "calendar_days": 0,
            "active_days": 0,
            "missing_days": [],
        },
        "kpis": {
            "cycles": 0,
            "pieces": 0,
            "pairs": 0.0,
            "cut_hours": 0.0,
            "window_hours": 0.0,
            "idle_hours": 0.0,
            "cut_util_pct": 0.0,
            "pieces_per_cut_hour": 0.0,
            "pairs_per_cut_hour": 0.0,
            "pairs_per_12h": 0,
            "pieces_per_active_day": 0.0,
            "pairs_per_active_day": 0.0,
            "median_cycle_s": None,
            "p90_cycle_s": None,
            "feed_m": 0.0,
            "mm_per_piece": 0.0,
            "unnamed_pct": 0.0,
            "distinct_models": 0,
        },
        "daily": [],
        "daily_hours": {},
        "models": [],
        "shifts": [],
        "shifts_3": [],
        "daily_shifts": {},
        "daily_shifts_3": {},
        "weekly": [],
        "gap_buckets": [],
        "changeovers": {
            "changeover_count": 0,
            "changeover_hours": 0.0,
            "median_changeover_s": None,
            "same_model_count": 0,
            "same_model_hours": 0.0,
            "median_same_model_s": None,
        },
        "top_gaps": [],
        "gaps_by_day": {},
    }


def build_report_data(
    worklog_dir: Path,
    machine: str = MACHINE,
    start_date: str | None = None,
    end_date: str | None = None,
    window: str | None = None,
    db_path: Path | None = None,
) -> dict:
    default_start, default_end = machine_date_range(machine)
    effective_start = start_date or default_start
    effective_end = end_date or default_end
    try:
        data = _enrich(
            analyze(
                worklog_dir,
                pair_threshold(machine),
                effective_start,
                effective_end,
                window=window,
                db_path=db_path,
                machine=machine,
            )
        )
    except NoWorklogRecordsError:
        payload = empty_report_data(machine, window=window)
        payload["period"]["start"] = effective_start
        payload["period"]["end"] = effective_end
        return payload
    summary = data["summary"]
    daily = []
    for stats in data["days"].values():
        gap = stats.biggest_gap
        daily.append({
            "date": stats.day,
            "weekday": stats.weekday,
            "first": stats.first,
            "last": stats.last,
            "cycles": stats.cycles,
            "pieces": round(stats.pieces),
            "layers": stats.layers,
            "pairs": round(stats.pairs, 1),
            "cut_h": round(stats.cut_s / 3600, 2),
            "window_h": round(stats.window_s / 3600, 2),
            "cut_util_pct": _num((stats.cut_utilization or 0) * 100),
            "pcs_per_cut_h": _num(stats.pieces_per_cut_hour),
            "pairs_per_cut_h": _num(stats.pairs_per_cut_hour),
            "idle_over_5min_h": round(stats.idle_over_5min_s / 3600, 2),
            "biggest_gap_min": _num(gap.seconds / 60) if gap else None,
        })
    daily_hours = {}
    for day, rows in data["daily_hours"].items():
        daily_hours[day] = [{
            "hour": row["hour"],
            "cycles": row["cycles"],
            "pieces": round(row["pieces"]),
            "layers": row.get("layers", []),
            "pairs": round(row["pairs"], 1),
            "cut_h": round(row["cut_s"] / 3600, 2),
            "first": row["first"],
            "last": row["last"],
            "models": [
                {
                    "model": model["model"],
                    "cycles": model["cycles"],
                    "pieces": round(model["pieces"]),
                }
                for model in row["models"]
            ],
        } for row in rows]
    def gap_payload(gap):
        return {
            "date": gap.day,
            "start": gap.start,
            "end": gap.end,
            "start_at": gap.start_at,
            "end_at": gap.end_at,
            "seconds": round(gap.seconds),
            "minutes": round(gap.seconds / 60),
            "prev_model": gap.prev_model,
            "next_model": gap.next_model,
            "changeover": gap.changeover,
        }

    def shift_payload(rows: list[dict]) -> list[dict]:
        return [
            {
                "shift": row["shift"],
                "active_days": row["active_days"],
                "cycles": row["cycles"],
                "pieces": round(row["pieces"]),
                "pairs": round(row["pairs"], 1),
                "cut_h": round(row["cut_s"] / 3600, 1),
                "pcs_per_day": _num(row["pieces_per_active_day"]),
                "pairs_per_day": _num(row["pairs_per_active_day"]),
            }
            for row in rows
        ]

    result = {
        "machine": {"id": machine, "pair_threshold": summary["pair_threshold"]},
        "period": {
            "start": summary.get("start_date"),
            "end": summary.get("end_date"),
            "window": summary.get("window", "full"),
            "first_day": summary["first_day"],
            "last_day": summary["last_day"],
            "calendar_days": summary["calendar_days"],
            "active_days": summary["active_days"],
            "missing_days": summary["missing_days"],
        },
        "kpis": {
            "cycles": summary["cycles"],
            "pieces": round(summary["pieces"]),
            "pairs": round(summary["pairs"], 1),
            "cut_hours": round(summary["cut_hours"], 1),
            "window_hours": round(summary["window_hours"], 1),
            "idle_hours": round(summary["idle_hours"], 1),
            "cut_util_pct": _num((summary["cut_utilization"] or 0) * 100),
            "pieces_per_cut_hour": _num(summary["pieces_per_cut_hour"]),
            "pairs_per_cut_hour": summary["pairs_per_cut_hour"],
            "pairs_per_12h": round(summary["pairs_per_cut_hour"] * 12),
            "pieces_per_active_day": _num(summary["pieces_per_active_day"]),
            "pairs_per_active_day": summary["pairs_per_active_day"],
            "median_cycle_s": _num(summary["median_cycle_s"]),
            "p90_cycle_s": _num(summary["p90_cycle_s"]),
            "feed_m": round(summary["feed_m"], 1),
            "mm_per_piece": _num(summary["mm_per_piece"]),
            "unnamed_pct": round(summary["unnamed_pct"], 1),
            "distinct_models": summary["distinct_models"],
        },
        "daily": daily,
        "daily_hours": daily_hours,
        "models": [
            {
                "model": row["model"],
                "cycles": row["cycles"],
                "pieces": round(row["pieces"]),
                "pairs": round(row["pairs"], 1),
                "share_pct": round(row["share_pct"], 1),
                "cut_h": round(row["cut_s"] / 3600, 1),
            }
            for row in data["models"]
        ],
        "shifts": _shift_payload(data["shifts"]),
        "shifts_3": _shift_payload(data["three_shifts"]),
        "daily_shifts": _daily_shift_payload(data["daily_shifts"]),
        "daily_shifts_3": _daily_shift_payload(data["daily_three_shifts"]),
        "weekly": [
            {
                "week": row["week"],
                "active_days": row["active_days"],
                "pieces": round(row["pieces"]),
                "pairs": round(row["pairs"], 1),
                "cut_h": round(row["cut_hours"], 1),
                "pairs_per_cut_h": _num(row["pairs_per_cut_hour"]),
            }
            for row in data["weekly"]
        ],
        "gap_buckets": [
            {
                "bucket": row["bucket"],
                "count": row["count"],
                "hours": round(row["hours"], 1),
                "changeovers": row["changeovers"],
            }
            for row in data["gap_buckets"]
        ],
        "changeovers": {
            key: _num(value) if isinstance(value, float) else value
            for key, value in data["changeovers"].items()
        },
        "top_gaps": [gap_payload(gap) for gap in data["top_gaps"]],
        "gaps_by_day": {
            day: [gap_payload(gap) for gap in gaps]
            for day, gaps in data["gaps_by_day"].items()
        },
    }
    return result


def write_json(data: dict, path: Path) -> None:
    summary = dict(data["summary"])
    summary["changeovers"] = data["changeovers"]
    summary["gap_buckets"] = data["gap_buckets"]
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csvs(data: dict, outdir: Path) -> dict[str, Path]:
    paths: dict[str, Path] = {}

    daily_path = outdir / "daily.csv"
    with daily_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "date", "weekday", "first_cut_end", "last_cut_end", "cycles", "pieces", "pairs",
            "cut_hours", "window_hours", "cut_utilization_pct", "pieces_per_cut_hour", "pairs_per_cut_hour",
            "pieces_per_window_hour", "pieces_per_cycle", "median_cycle_s",
            "feed_m", "mm_per_piece", "idle_over_5min_h", "biggest_gap",
        ])
        for stats in data["days"].values():
            gap = stats.biggest_gap
            writer.writerow([
                stats.day, stats.weekday, stats.first, stats.last, stats.cycles,
                round(stats.pieces), round(stats.pairs, 1),
                round(stats.cut_s / 3600, 2), round(stats.window_s / 3600, 2),
                round((stats.cut_utilization or 0) * 100, 1),
                round(stats.pieces_per_cut_hour or 0, 1), round(stats.pairs_per_cut_hour or 0, 1),
                round(stats.pieces_per_window_hour or 0, 1),
                round(stats.pieces_per_cycle or 0, 2), round(stats.avg_cycle_s or 0, 1),
                round(stats.feed_mm / 1000, 1), round(stats.mm_per_piece or 0, 1),
                round(stats.idle_over_5min_s / 3600, 2),
                "" if gap is None else f"{gap.start}->{gap.end} ({gap.seconds / 60:.0f} min)",
            ])
    paths["daily"] = daily_path

    cycles_path = outdir / "cycles.csv"
    with cycles_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "seq", "record_time", "model", "mode", "pieces", "pairs", "cut_s", "cut_s_effective", "feed_mm", "flags"])
        for cycle in data["cycles"]:
            writer.writerow([
                cycle.day, cycle.seq, cycle.time, cycle.model_raw, cycle.mode,
                cycle.pieces, round(cycle.pairs, 1), cycle.cut_s, cycle.effective_cut_s, cycle.feed_mm, "|".join(cycle.flags),
            ])
    paths["cycles"] = cycles_path

    models_path = outdir / "models.csv"
    with models_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["model", "cycles", "pieces", "pairs", "share_pct", "pieces_per_cycle", "cut_hours", "feed_m", "mm_per_piece"])
        for row in data["models"]:
            writer.writerow([
                row["model"], row["cycles"], round(row["pieces"]), round(row["pairs"], 1), round(row["share_pct"], 2),
                round(row["pieces_per_cycle"], 2), round(row["cut_s"] / 3600, 2),
                round(row["feed_m"], 1), round(row["mm_per_piece"] or 0, 1),
            ])
    paths["models"] = models_path

    stops_path = outdir / "stops.csv"
    with stops_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "gap_start", "gap_end", "minutes", "prev_model", "next_model", "model_change"])
        for stats in data["days"].values():
            for gap in sorted(stats.gaps, key=lambda item: item.seconds, reverse=True):
                if gap.seconds < 180:
                    continue
                writer.writerow([
                    gap.day, gap.start, gap.end, round(gap.seconds / 60, 1),
                    gap.prev_model, gap.next_model, gap.changeover,
                ])
    paths["stops"] = stops_path
    return paths


def write_excel(data: dict, path: Path, machine: str = MACHINE) -> None:
    workbook = Workbook()
    head_fill = PatternFill("solid", fgColor="0F6E6E")
    head_font = Font(color="FFFFFF", bold=True)
    bold = Font(bold=True)

    def sheet(title: str, headers: list[str], rows: list[list], widths: list[int] | None = None):
        worksheet = workbook.create_sheet(title)
        worksheet.append(headers)
        for cell in worksheet[1]:
            cell.fill = head_fill
            cell.font = head_font
            cell.alignment = Alignment(vertical="center")
        for row in rows:
            worksheet.append(row)
        worksheet.freeze_panes = "A2"
        for index, header in enumerate(headers, start=1):
            width = widths[index - 1] if widths and index - 1 < len(widths) else max(12, len(header) + 4)
            worksheet.column_dimensions[get_column_letter(index)].width = width
        return worksheet

    summary = data["summary"]
    overview = workbook.active
    overview.title = "Summary"
    metrics = [
        ("Machine", machine),
        ("Worklog", summary["worklog"]),
        ("Generated", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ("Period", f"{summary['first_day']} to {summary['last_day']}"),
        ("Filter applied", f"{summary.get('start_date') or 'all'} to {summary.get('end_date') or 'latest'}"),
        ("Calendar days", summary["calendar_days"]),
        ("Active production days", summary["active_days"]),
        ("Missing / no-production days", ", ".join(summary["missing_days"]) or "none"),
        ("Cutting cycles (passes)", summary["cycles"]),
        ("Pieces (WorkCount)", round(summary["pieces"])),
        (f"Pairs (production day >{summary['pair_threshold']} => pieces / 4)", round(summary["pairs"], 1)),
        ("Pure cutting hours", round(summary["cut_hours"], 1)),
        ("Machine-on window hours (first to last cut)", round(summary["window_hours"], 1)),
        ("Cut utilization (cut / window)", round((summary["cut_utilization"] or 0) * 100, 1)),
        ("Pieces per cut-hour", round(summary["pieces_per_cut_hour"] or 0, 1)),
        ("Pairs per cut-hour", summary["pairs_per_cut_hour"]),
        ("Pairs per 12h pure cutting", round(summary["pairs_per_cut_hour"] * 12)),
        ("Pieces per window-hour", round(summary["pieces_per_window_hour"] or 0, 1)),
        ("Pieces per active day", round(summary["pieces_per_active_day"] or 0)),
        ("Pairs per active day", summary["pairs_per_active_day"]),
        ("Average pieces per cycle", round(summary["avg_pieces_per_cycle"] or 0, 2)),
        ("Median cycle time (s)", summary["median_cycle_s"]),
        ("P90 cycle time (s)", summary["p90_cycle_s"]),
        ("Material fed (m)", round(summary["feed_m"], 1)),
        ("Material per piece (mm)", round(summary["mm_per_piece"] or 0, 1)),
        ("Unnamed-model pieces (%)", round(summary["unnamed_pct"], 1)),
        ("Median changeover (min)", round((data["changeovers"]["median_changeover_s"] or 0) / 60, 1)),
    ]
    overview.append(["Metric", "Value"])
    for cell in overview[1]:
        cell.fill = head_fill
        cell.font = head_font
    for key, value in metrics:
        overview.append([key, value])
    overview.column_dimensions["A"].width = 46
    overview.column_dimensions["B"].width = 62
    for row in overview.iter_rows(min_row=2, max_col=1):
        row[0].font = bold

    sheet(
        "Daily",
        ["date", "weekday", "first", "last", "cycles", "pieces", "pairs", "cut_h", "window_h",
         "cut_util_%", "pcs_cut_h", "pairs_cut_h", "pcs_window_h", "pcs_cycle", "median_cycle_s", "feed_m", "mm_pc"],
        [
            [
                stats.day, stats.weekday, stats.first, stats.last, stats.cycles, round(stats.pieces),
                round(stats.pairs, 1),
                round(stats.cut_s / 3600, 2), round(stats.window_s / 3600, 2),
                round((stats.cut_utilization or 0) * 100, 1), round(stats.pieces_per_cut_hour or 0, 1),
                round(stats.pairs_per_cut_hour or 0, 1),
                round(stats.pieces_per_window_hour or 0, 1), round(stats.pieces_per_cycle or 0, 2),
                round(stats.avg_cycle_s or 0, 1), round(stats.feed_mm / 1000, 1),
                round(stats.mm_per_piece or 0, 1),
            ]
            for stats in data["days"].values()
        ],
    )
    cut_rows: list[list] = []
    month_name = None
    month_acc = None

    def _cut_subtotal(month: str, acc: dict) -> list:
        hours = acc["cut_s"] / 3600
        return [
            month, f"TỔNG {month}", "", acc["days"], acc["cycles"], round(acc["pieces"]),
            round(acc["pairs"], 1), round(hours, 2), round(acc["window_s"] / 3600, 2),
            round(acc["cut_s"] / acc["window_s"] * 100, 1) if acc["window_s"] else 0,
            round(acc["pairs"] / hours, 1) if hours else 0, "subtotal",
        ]

    for stats in data["days"].values():
        month = stats.day[:7]
        if month != month_name:
            if month_acc is not None:
                cut_rows.append(_cut_subtotal(month_name, month_acc))
            month_name = month
            month_acc = {"days": 0, "cycles": 0, "pieces": 0, "pairs": 0, "cut_s": 0.0, "window_s": 0.0}
        month_acc["days"] += 1
        month_acc["cycles"] += stats.cycles
        month_acc["pieces"] += stats.pieces
        month_acc["pairs"] += stats.pairs
        month_acc["cut_s"] += stats.cut_s
        month_acc["window_s"] += stats.window_s
        hours = stats.cut_s / 3600
        cut_rows.append([
            month, stats.day, stats.weekday, "", stats.cycles, round(stats.pieces),
            round(stats.pairs, 1), round(hours, 2),
            round(stats.window_s / 3600, 2), round((stats.cut_utilization or 0) * 100, 1),
            round(stats.pieces_per_cut_hour or 0, 1), "day",
        ])
    if month_acc is not None:
        cut_rows.append(_cut_subtotal(month_name, month_acc))

    cut_sheet = sheet(
        "CutHoursByDay",
        ["month", "date", "weekday", "days_run", "cycles", "pieces", "pairs", "cut_h", "window_h",
         "cut_util_%", "pcs_cut_h", "row_type"],
        cut_rows,
        widths=[12, 16, 12, 10, 10, 10, 10, 10, 10, 12, 12, 12],
    )
    for row_index, row in enumerate(cut_rows, start=2):
        if row[-1] == "subtotal":
            for cell in cut_sheet[row_index]:
                cell.font = bold
            for cell in cut_sheet[row_index]:
                cell.fill = PatternFill("solid", fgColor="E6F2F2")

    sheet(
        "DailyHours",
        ["date", "hour", "cycles", "pieces", "pairs", "cut_h", "active_min", "first", "last", "pcs_cut_h", "pairs_cut_h", "shift"],
        [
            [
                day, row["hour"], row["cycles"], round(row["pieces"]), round(row["pairs"], 1),
                round(row["cut_s"] / 3600, 2),
                round(row["window_s"] / 60, 1), row["first"], row["last"],
                round(row["pieces_per_cut_hour"] or 0, 1), round(row["pairs_per_cut_hour"] or 0, 1),
                shift_label(row["hour"] * 3600 + 1800),
            ]
            for day, rows in data["daily_hours"].items()
            for row in rows
        ],
        widths=[13, 8, 10, 10, 10, 10, 12, 11, 11, 12, 12, 18],
    )
    sheet(
        "Shifts",
        ["shift", "active_days", "cycles", "pieces", "pairs", "cut_h", "pcs_per_active_day",
         "pairs_per_shift_day", "pcs_per_cut_h", "pairs_per_cut_h"],
        [
            [
                row["shift"], row["active_days"], row["cycles"], round(row["pieces"]),
                round(row["pairs"], 1), round(row["cut_s"] / 3600, 1),
                round(row["pieces_per_active_day"] or 0), round(row["pairs_per_active_day"] or 0, 1),
                round(row["pieces_per_cut_hour"] or 0, 1), round(row["pairs_per_cut_hour"] or 0, 1),
            ]
            for row in data["shifts"]
        ],
    )
    sheet(
        "Hours",
        ["hour", "cycles", "pieces", "pairs", "cut_h", "pcs_per_cut_h", "pairs_per_cut_h"],
        [[row["hour"], row["cycles"], round(row["pieces"]), round(row["pairs"], 1),
          round(row["cut_s"] / 3600, 2), round(row["pieces_per_cut_hour"] or 0, 1),
          round(row["pairs_per_cut_hour"] or 0, 1)] for row in data["hourly"]],
    )
    sheet(
        "Models",
        ["model", "cycles", "pieces", "pairs", "share_%", "pcs_cycle", "cut_h", "feed_m", "mm_pc"],
        [
            [
                row["model"], row["cycles"], round(row["pieces"]), round(row["pairs"], 1), round(row["share_pct"], 2),
                round(row["pieces_per_cycle"], 2), round(row["cut_s"] / 3600, 2),
                round(row["feed_m"], 1), round(row["mm_per_piece"] or 0, 1),
            ]
            for row in data["models"]
        ],
        widths=[34, 10, 10, 10, 10, 12, 10, 12, 10],
    )
    sheet(
        "Stops",
        ["bucket", "count", "hours", "changeovers"],
        [[row["bucket"], row["count"], round(row["hours"], 2), row["changeovers"]] for row in data["gap_buckets"]],
    )
    detail_rows = []
    for stats in data["days"].values():
        for gap in stats.gaps:
            if gap.seconds < 180:
                continue
            detail_rows.append([
                gap.day, gap.start, gap.end, round(gap.seconds / 60, 1),
                gap.prev_model, gap.next_model, "yes" if gap.changeover else "no",
            ])
    sheet("StopsDetail", ["date", "start", "end", "minutes", "prev_model", "next_model", "model_change"], detail_rows)
    sheet(
        "Weekly",
        ["week", "active_days", "pieces", "pairs", "cut_h", "cut_util_%", "pcs_cut_h"],
        [
            [
                row["week"], row["active_days"], round(row["pieces"]), round(row["pairs"], 1), round(row["cut_hours"], 1),
                round((row["cut_utilization"] or 0) * 100, 1), round(row["pieces_per_cut_hour"] or 0, 1),
            ]
            for row in data["weekly"]
        ],
    )
    flags = summary["data_flags"]
    sheet(
        "DataQuality",
        ["flag", "records", "handling"],
        [
            ["UNNAMED_MODEL", flags.get("UNNAMED_MODEL", 0), "Model name is 'Chua dat ten'; grouped as UNNAMED"],
            ["NEGATIVE_CUT_TIME", flags.get("NEGATIVE_CUT_TIME", 0), "Clock wrap on first post-midnight pass; cut time normalized as WorkTime + 86400"],
            ["LONG_CUT", flags.get("LONG_CUT", 0), "Cut time > 10 min; retained as complex/large model"],
            ["ZERO_FEED", flags.get("ZERO_FEED", 0), "FeedLength = 0; material total understated"],
            ["NO_PART_DETAIL", flags.get("NO_PART_DETAIL", 0), "Detail JSON empty; piece count from WorkCount only"],
        ],
        widths=[24, 12, 78],
    )
    workbook.save(path)


def generate(
    worklog_dir: Path,
    outdir: Path,
    machine: str = MACHINE,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    default_start, default_end = machine_date_range(machine)
    data = _enrich(
        analyze(
            worklog_dir,
            pair_threshold(machine),
            start_date or default_start,
            end_date or default_end,
        )
    )
    paths = write_csvs(data, outdir)
    json_path = outdir / "summary.json"
    write_json(data, json_path)
    paths["json"] = json_path
    excel_path = outdir / "productivity_report.xlsx"
    write_excel(data, excel_path, machine)
    paths["excel"] = excel_path
    html_path = outdir / "productivity_report.html"
    html_path.write_text(render_html(data, machine), encoding="utf-8")
    paths["html"] = html_path
    return paths
