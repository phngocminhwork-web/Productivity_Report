from __future__ import annotations

from collections import defaultdict
from html import escape
from pathlib import Path
from statistics import median

from .analyzer import (
    DAY_SHIFT,
    NIGHT_SHIFT,
    UNNAMED,
    analyze,
    machine_date_range,
    pair_threshold,
    shift_day,
    shift_label,
)
from .html_report import CSS, _num, _pairs, _pct, _table


def _clock_seconds(text: str) -> int:
    hour, minute, second = (int(part) for part in text.split(":"))
    return hour * 3600 + minute * 60 + second


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round(q * (len(ordered) - 1))))]


def _safe_ratio(value: float | None, baseline: float | None) -> float | None:
    if value is None or not baseline:
        return None
    return value / baseline


def build_shift_metrics(data: dict, machine: str) -> dict:
    total_pieces = data["summary"]["pieces"] or 1.0
    total_pairs = data["summary"]["pairs"] or 1.0
    shift_rows = {row["shift"]: row for row in data["shifts"]}
    cycle_groups: dict[str, list] = {DAY_SHIFT: [], NIGHT_SHIFT: []}
    for cycle in data["cycles"]:
        cycle_groups[shift_label(cycle.second)].append(cycle)

    shifts = {}
    for label in (DAY_SHIFT, NIGHT_SHIFT):
        cycles = cycle_groups[label]
        row = shift_rows[label]
        cut_s = sum(cycle.effective_cut_s for cycle in cycles)
        pieces = sum(cycle.pieces for cycle in cycles)
        pairs = sum(cycle.pairs for cycle in cycles)
        cut_hours = cut_s / 3600
        window_hours = row["active_days"] * 12
        cycle_times = [cycle.effective_cut_s for cycle in cycles if cycle.effective_cut_s > 0]
        unnamed_pieces = sum(cycle.pieces for cycle in cycles if cycle.model == UNNAMED)
        model_groups: dict[str, list] = defaultdict(list)
        for cycle in cycles:
            model_groups[cycle.model].append(cycle)
        top_models = []
        for key, items in sorted(model_groups.items(), key=lambda pair: sum(c.pieces for c in pair[1]), reverse=True)[:5]:
            model_pieces = sum(cycle.pieces for cycle in items)
            display = "UNNAMED (Chưa đặt tên)" if key == UNNAMED else items[0].model_raw
            top_models.append(
                {
                    "model": display,
                    "cycles": len(items),
                    "pieces": model_pieces,
                    "pairs": sum(cycle.pairs for cycle in items),
                    "share_pct": model_pieces / (pieces or 1.0) * 100,
                }
            )
        shifts[label] = {
            "shift": label,
            "active_days": row["active_days"],
            "cycles": len(cycles),
            "pieces": pieces,
            "pairs": pairs,
            "cut_hours": cut_hours,
            "window_hours": window_hours,
            "idle_hours": max(window_hours - cut_hours, 0.0),
            "utilization_pct": cut_hours / window_hours * 100 if window_hours else None,
            "pieces_per_cut_hour": pieces / cut_hours if cut_hours else None,
            "pairs_per_cut_hour": pairs / cut_hours if cut_hours else None,
            "pieces_per_shift_day": pieces / row["active_days"] if row["active_days"] else None,
            "pairs_per_shift_day": pairs / row["active_days"] if row["active_days"] else None,
            "pieces_per_cycle": pieces / len(cycles) if cycles else None,
            "median_cycle_s": median(cycle_times) if cycle_times else None,
            "median_cut_s": median(cycle_times) if cycle_times else None,
            "p90_cut_s": _percentile(cycle_times, 0.9),
            "unnamed_pct": unnamed_pieces / pieces * 100 if pieces else None,
            "stop_hours": 0.0,
            "stop_count": 0,
            "long_stop_hours": 0.0,
            "changeover_hours": 0.0,
            "share_pieces_pct": pieces / total_pieces * 100,
            "share_pairs_pct": pairs / total_pairs * 100,
            "top_models": top_models,
        }

    for day in data["days"].values():
        for gap in day.gaps:
            label = shift_label(_clock_seconds(gap.start))
            bucket = shifts[label]
            bucket["stop_hours"] += gap.seconds / 3600
            bucket["stop_count"] += 1
            if gap.seconds >= 3600:
                bucket["long_stop_hours"] += gap.seconds / 3600
            if gap.changeover:
                bucket["changeover_hours"] += gap.seconds / 3600

    day_stats, night_stats = shifts[DAY_SHIFT], shifts[NIGHT_SHIFT]
    comparison = {
        "day_to_night_pieces_ratio": _safe_ratio(day_stats["pieces"], night_stats["pieces"]),
        "day_to_night_pairs_ratio": _safe_ratio(day_stats["pairs"], night_stats["pairs"]),
        "night_minus_day_cut_hours": night_stats["cut_hours"] - day_stats["cut_hours"],
        "night_cut_share_pct": night_stats["cut_hours"] / (day_stats["cut_hours"] + night_stats["cut_hours"]) * 100
        if day_stats["cut_hours"] + night_stats["cut_hours"]
        else None,
        "night_piece_share_pct": night_stats["share_pieces_pct"],
        "night_throughput_delta_pct": (
            (night_stats["pieces_per_cut_hour"] / day_stats["pieces_per_cut_hour"] - 1) * 100
            if day_stats["pieces_per_cut_hour"]
            else None
        ),
        "night_utilization_delta_pp": (
            night_stats["utilization_pct"] - day_stats["utilization_pct"]
            if night_stats["utilization_pct"] is not None and day_stats["utilization_pct"] is not None
            else None
        ),
    }
    summary = data["summary"]
    return {
        "machine": machine,
        "period": f"{summary['first_day']} → {summary['last_day']}",
        "filter": summary.get("start_date") or "all -> latest",
        "pair_threshold": summary.get("pair_threshold"),
        "shifts": shifts,
        "comparison": comparison,
    }


def build_insights(metrics: dict) -> list[str]:
    day = metrics["shifts"][DAY_SHIFT]
    night = metrics["shifts"][NIGHT_SHIFT]
    comparison = metrics["comparison"]
    insights = []
    cut_delta = comparison.get("night_minus_day_cut_hours") or 0
    if cut_delta > 0 and night["pieces"] < day["pieces"]:
        insights.append(
            f"<b>Ca đêm cắt nhiều hơn</b> {cut_delta:.1f} giờ nhưng sản lượng thấp hơn "
            f"{_num(day['pieces'] - night['pieces'])} chi tiết — hiệu suất ca đêm đang thua ca ngày."
        )
    if day.get("pieces_per_cut_hour") and night.get("pieces_per_cut_hour"):
        gap_pct = abs(comparison.get("night_throughput_delta_pct") or 0)
        leader = "ca ngày" if day["pieces_per_cut_hour"] >= night["pieces_per_cut_hour"] else "ca đêm"
        insights.append(
            f"{leader[0].upper() + leader[1:]} cao hơn {gap_pct:.1f}% về chi tiết/giờ cắt: "
            f"ngày {_num(day['pieces_per_cut_hour'])} · đêm {_num(night['pieces_per_cut_hour'])}."
        )
    day_shift_days = day.get("active_days") or 0
    night_shift_days = night.get("active_days") or 0
    if day_shift_days > night_shift_days:
        insights.append(
            f"Ca đêm chạy ít hơn {day_shift_days - night_shift_days} ca so với ca ngày ({night_shift_days} so với {day_shift_days}); "
            "đây là nguyên nhân chính khiến sản lượng hai ca gần cân bằng dù nhịp cắt khác nhau."
        )
    day_stops = day.get("stop_hours") or 0
    night_stops = night.get("stop_hours") or 0
    if night_stops > day_stops:
        insights.append(
            f"Tổn thất dừng ca đêm cao hơn {night_stops - day_stops:.1f} giờ "
            f"({_num(night.get('stop_count') or 0)} lần dừng, trong đó {night.get('long_stop_hours') or 0:.1f} h dừng ≥60 phút)."
        )
    day_unnamed = day.get("unnamed_pct") or 0
    night_unnamed = night.get("unnamed_pct") or 0
    if day_unnamed or night_unnamed:
        insights.append(
            f"Tỷ lệ model chưa đặt tên: ca ngày {_num(day_unnamed, 1)}%, "
            f"ca đêm {_num(night_unnamed, 1)}% — cần chặn cắt khi thiếu tên model."
        )
    if comparison.get("night_cut_share_pct") is not None:
        cut_share = comparison["night_cut_share_pct"]
        piece_share = night.get("share_pieces_pct") or 0
        if cut_share > piece_share:
            insights.append(
                f"Ca đêm chiếm {_num(cut_share, 1)}% giờ cắt nhưng chỉ {_num(piece_share, 1)}% sản lượng; "
                "đây là chỉ số đánh giá năng lực ca đêm."
            )
        else:
            insights.append(
                f"Ca đêm chiếm {_num(cut_share, 1)}% giờ cắt và {_num(piece_share, 1)}% sản lượng — "
                "năng suất trên mỗi giờ cắt cao hơn ca ngày."
            )
    return insights


def _bar(label: str, day_value: float, night_value: float, unit: str) -> str:
    total = day_value + night_value
    day_pct = day_value / total * 100 if total else 0.0
    night_pct = 100 - day_pct if total else 0.0
    return f"""<div class="bar-row">
  <div class="bar-label">{escape(label)}</div>
  <div class="bar-track"><span class="bar-day" style="width:{day_pct:.1f}%"></span><span class="bar-night" style="width:{night_pct:.1f}%"></span></div>
  <div class="bar-value">{_num(day_value, 1)} / {_num(night_value, 1)} {unit}</div>
</div>"""


def _render_machine(metrics: dict) -> str:
    day = metrics["shifts"][DAY_SHIFT]
    night = metrics["shifts"][NIGHT_SHIFT]
    comparison = metrics["comparison"]
    overview_rows = []
    detail_rows = []
    for stats in (day, night):
        overview_rows.append(
            [
                stats["shift"],
                _num(stats["active_days"]),
                _num(stats["cycles"]),
                _num(stats["pieces"]),
                _pairs(stats["pairs"]),
                _num(stats["cut_hours"], 1),
                _num(stats["utilization_pct"], 1) + "%",
                _num(stats["pieces_per_shift_day"]),
            ]
        )
        detail_rows.append(
            [
                stats["shift"],
                _num(stats["pieces_per_cut_hour"]),
                _num(stats["pairs_per_cut_hour"], 1),
                _num(stats["pieces_per_cycle"], 1),
                _num(stats["median_cut_s"] / 60 if stats["median_cut_s"] else None, 1) + " phút",
                _num(stats["median_cycle_s"] / 60 if stats["median_cycle_s"] else None, 1) + " phút",
                _num(stats["unnamed_pct"], 1) + "%",
                _num(stats["stop_hours"], 1),
                _num(stats["long_stop_hours"], 1),
            ]
        )
    model_rows = []
    for stats in (day, night):
        for model in stats["top_models"]:
            model_rows.append(
                [
                    stats["shift"],
                    escape(model["model"]),
                    _num(model["cycles"]),
                    _num(model["pieces"]),
                    _pairs(model["pairs"]),
                    _num(model["share_pct"], 1) + "%",
                ]
            )
    insights = build_insights(metrics)
    insight_html = "".join(
        f'<li class="{"warn" if index < 2 else ""}">{text}</li>' for index, text in enumerate(insights)
    )
    overview_num_cols = {1, 2, 3, 4, 5, 6, 7}
    detail_num_cols = {1, 2, 3, 8, 9}
    model_num_cols = {2, 3, 4, 5}
    return f"""<section>
  <h2>{escape(metrics['machine'])} · {escape(metrics['period'])}</h2>
  <p class="note">Lọc: {escape(metrics['filter'])} · ngưỡng đôi &gt;{_num(metrics['pair_threshold'])} · mỗi ca có khung 12 giờ.</p>
  <div class="grid2">
    <div>
      <h3>Phân bổ sản lượng và thời gian cắt</h3>
      {_bar('Chi tiết', day['pieces'], night['pieces'], 'chi tiết')}
      {_bar('Đôi', day['pairs'], night['pairs'], 'đôi')}
      {_bar('Giờ cắt', day['cut_hours'], night['cut_hours'], 'giờ')}
      {_bar('Chi tiết/giờ cắt', day['pieces_per_cut_hour'] or 0, night['pieces_per_cut_hour'] or 0, 'chi tiết/h')}
    </div>
    <div>
      <h3>Chênh lệch đáng chú ý</h3>
      <ul class="findings">{insight_html}</ul>
    </div>
  </div>
  <h3>Tổng quan theo ca</h3>
  <div class="scroll">{_table(['Ca', 'Số ca', 'Lượt cắt', 'Chi tiết', 'Đôi', 'Giờ cắt', 'Hữu ích khung ca', 'Chi tiết/ca'], overview_rows, num_cols=overview_num_cols, sortable=False)}</div>
  <h3>Hiệu suất và tổn thất</h3>
  <div class="scroll">{_table(['Ca', 'Chi tiết/h cắt', 'Đôi/h cắt', 'Chi tiết/lượt', 'Trung vị cắt', 'Trung vị chu kỳ', 'Chưa đặt tên', 'Dừng (h)', 'Dừng ≥60p (h)'], detail_rows, num_cols=detail_num_cols, sortable=False)}</div>
  <h3>Top model theo ca</h3>
  <div class="scroll">{_table(['Ca', 'Model', 'Lượt', 'Chi tiết', 'Đôi', 'Tỷ trọng'], model_rows, num_cols=model_num_cols, sortable=False)}</div>
</section>"""


def generate(reports: list[tuple[str, Path]], out_path: Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sections = []
    for machine, worklog_dir in reports:
        start, end = machine_date_range(machine)
        data = analyze(
            Path(worklog_dir),
            threshold=pair_threshold(machine),
            start_date=start,
            end_date=end,
        )
        sections.append(_render_machine(build_shift_metrics(data, machine)))
    html = f"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>So sánh ca ngày / ca đêm</title>
<style>{CSS}
.bar-row{{display:grid;grid-template-columns:150px 1fr 190px;gap:12px;align-items:center;margin:9px 0;font-size:12.5px}}
.bar-label{{color:#67727f}}
.bar-track{{height:16px;background:#eef2f5;border-radius:9px;overflow:hidden;display:flex}}
.bar-day{{background:#0f6e6e;height:100%}}
.bar-night{{background:#7aa5b8;height:100%}}
.bar-value{{text-align:right;color:#1b2430;font-weight:600}}
h3{{font-size:15px;margin:20px 0 8px}}
</style></head><body><div class="wrap">
<header class="top">
  <h1>So sánh ca ngày / ca đêm</h1>
  <div class="sub">Phân tích sâu theo khung ca mới: ngày 07:10–19:10, đêm 19:10–07:10 hôm sau</div>
</header>
{''.join(sections)}
<section>
  <h2>Cách đọc</h2>
  <p class="note">Sản lượng quy về đôi theo ngưỡng từng máy. Lượt cắt trước 07:10 được gộp vào ca đêm của ngày trước. Khoảng dừng được gán theo thời điểm bắt đầu dừng; khoảng chạm ranh giới ca có thể nằm hai phía. Giờ cắt là tổng WorkTime hợp lệ, không phải thời gian vận hành máy.</p>
</section>
</div></body></html>"""
    out_path.write_text(html, encoding="utf-8")
    return out_path
