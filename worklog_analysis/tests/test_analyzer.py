import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from worklog_analysis.analyzer import (
    DAY_SHIFT,
    NIGHT_SHIFT,
    THREE_SHIFTS,
    UNNAMED,
    analyze,
    build_daily,
    build_gap_buckets,
    gaps_by_day,
    load_cycles,
    load_cycles_db,
    machine_date_range,
    normalize_model,
    pair_divisor,
    production_day,
    production_hour,
    pair_threshold,
    shift_label,
    to_pairs,
)
from worklog_analysis.report import generate, render_report_html

GBK_MODE = "模板加工".encode("gb18030")


def _record(name: bytes, time: str, pieces: int, cut_s: int, feed: str, detail: dict | None = None) -> bytes:
    detail = detail or {"ModelLib": "", "WorkMode": 1, "data": [["R", pieces]]}
    return (
        b"Detail\t" + json.dumps(detail).encode()
        + b"\tFeedLength\t" + feed.encode()
        + b"\tFileName\t" + name
        + b"\tRecordTime\t" + time.encode()
        + b"\tWorkCount\t" + str(pieces).encode()
        + b"\tWorkMode\t" + GBK_MODE
        + b"\tWorkTime\t" + str(cut_s).encode()
        + b"\t\r\n"
    )


@pytest.fixture()
def worklog(tmp_path: Path) -> Path:
    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    day = (
        _record(b"880V15 MD 8T", "08:05:00", 5, 81, "334.00")
        + _record(b"880V15 MD 8T", "08:10:00", 4, 60, "300.00")
        + _record("Chưa đặt tên".encode("utf-8"), "08:20:00", 6, 70, "350.00")
    )
    (root / "2026-11" / "2026-11-2.dat").write_bytes(day)
    other = _record(b"MD 8T", "08:01:17", 5, -86318, "334.00")
    (root / "2026-11" / "2026-11-3.dat").write_bytes(other)
    return root


def test_load_cycles_accepts_lf_only_worklog(tmp_path: Path):
    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    records = (
        _record(b"MODEL A", "08:05:00", 5, 81, "334.00")
        + _record(b"MODEL A", "08:10:00", 4, 60, "300.00")
    ).replace(b"\r\n", b"\n")
    (root / "2026-11" / "2026-11-2.dat").write_bytes(records)
    cycles = load_cycles(root)
    assert len(cycles) == 2
    assert sum(cycle.pieces for cycle in cycles) == 9


def test_load_cycles_db_matches_dat_and_recomputes_pairs(worklog: Path, tmp_path: Path):
    db_path = tmp_path / "EM_06.db"
    with sqlite3.connect(db_path) as con:
        con.execute(
            """CREATE TABLE cycles (
                machine, day, file_day, seq, record_time, record_second,
                model_raw, model, mode, pieces, cut_s, feed_mm, parts, flags, pairs
            )"""
        )
        for cycle in load_cycles(worklog):
            con.execute(
                "INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    "EM_06", cycle.day, cycle.file_day, cycle.seq, cycle.time, cycle.second,
                    cycle.model_raw, cycle.model, cycle.mode, cycle.pieces, cycle.cut_s,
                    cycle.feed_mm, json.dumps(cycle.parts), json.dumps(cycle.flags), 0,
                ),
            )
    from_db = load_cycles_db(db_path, 650, "EM_06")
    from_dat = load_cycles(worklog)
    assert [(c.day, c.seq, c.pieces, c.effective_cut_s, c.flags) for c in from_db] == [
        (c.day, c.seq, c.pieces, c.effective_cut_s, c.flags) for c in from_dat
    ]
    assert sum(c.pairs for c in from_db) == pytest.approx(sum(c.pairs for c in from_dat))


def test_vamp_880v16_models_divide_by_4_on_em06_em07_only(tmp_path: Path):
    db_path = tmp_path / "vamp.db"
    rows = [
        ("880V16 M2E", 8),
        ("880V15 MD 8T", 6),
        ("V16 WB 8T", 4),
    ]
    with sqlite3.connect(db_path) as con:
        con.execute(
            """CREATE TABLE cycles (
                machine, day, file_day, seq, record_time, record_second,
                model_raw, model, mode, pieces, cut_s, feed_mm, parts, flags, pairs
            )"""
        )
        for machine in ("EM_06", "EM_07"):
            for seq, (model, pieces) in enumerate(rows, start=1):
                con.execute(
                    "INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        machine, "2026-11-02", "2026-11-02", seq, "08:00:00", 8 * 3600,
                        model, model, "", pieces, 60, 0, "[]", "[]", 0,
                    ),
                )
    vamp = load_cycles_db(db_path, 650, "EM_06")
    assert [(c.model, c.pairs) for c in vamp] == [
        ("880V16 M2E", 2.0),
        ("880V15 MD 8T", 3.0),
        ("V16 WB 8T", 2.0),
    ]
    assert load_cycles_db(db_path, 650, "EM_07")[0].pairs == 2.0
    assert load_cycles_db(db_path, 650, None)[0].pairs == 4.0


def test_normalize_model_collapses_unnamed_variants():
    assert normalize_model("Ch?a ??t tên") == UNNAMED
    assert normalize_model("Chưa đặt tên") == UNNAMED
    assert normalize_model("  md   8t ") == "MD 8T"
    assert normalize_model("") == UNNAMED


def test_load_cycles_decodes_mixed_encodings_and_normalizes_day(worklog: Path):
    cycles = load_cycles(worklog)
    assert len(cycles) == 4
    assert {cycle.day for cycle in cycles} == {"2026-11-02", "2026-11-03"}
    assert all(cycle.mode == "模板加工" for cycle in cycles)
    assert sum(1 for cycle in cycles if cycle.model == UNNAMED) == 1
    assert all(cycle.model != UNNAMED for cycle in cycles if cycle.day == "2026-11-02" and cycle.seq < 3)


def test_negative_cut_time_is_flagged_and_normalized(worklog: Path):
    cycles = load_cycles(worklog)
    days = build_daily(cycles)
    first = days["2026-11-02"]
    assert first.cycles == 3
    assert first.pieces == 15
    assert first.cut_s == 211
    assert first.window_s == pytest.approx(981)
    assert first.cut_utilization == pytest.approx(211 / 981)
    assert first.gaps[0].seconds == pytest.approx(240)
    assert first.gaps[0].changeover is False
    assert first.gaps[1].changeover is True

    negative = days["2026-11-03"]
    assert negative.cut_s == 82
    assert negative.window_s == pytest.approx(82)
    assert "NEGATIVE_CUT_TIME" in {cycle.flags[0] for cycle in cycles if cycle.day == "2026-11-03"}


def test_gap_buckets_cover_all_idle_time(worklog: Path):
    days = build_daily(load_cycles(worklog))
    buckets = build_gap_buckets(days)
    total_hours = sum(row["hours"] for row in buckets)
    idle_hours = sum(day.idle_s for day in days.values()) / 3600
    assert total_hours == pytest.approx(idle_hours)


def test_gaps_by_day_filters_short_gaps_and_keeps_absolute_times(worklog: Path):
    grouped = gaps_by_day(build_daily(load_cycles(worklog)))
    gaps = grouped["2026-11-02"]
    assert gaps
    assert all(gap.seconds >= 180 for gap in gaps)
    assert gaps == sorted(gaps, key=lambda gap: gap.start_at)
    assert all(gap.start_at.startswith("2026-11-02 ") for gap in gaps)
    assert all(gap.end_at.startswith("2026-11-02 ") for gap in gaps)


def test_analyze_summary_totals(worklog: Path):
    result = analyze(worklog)
    summary = result["summary"]
    assert summary["cycles"] == 4
    assert summary["pieces"] == 20
    assert summary["cut_hours"] == pytest.approx((211 + 82) / 3600)
    assert summary["data_flags"]["NEGATIVE_CUT_TIME"] == 1
    assert summary["distinct_models"] == 3


def test_daily_hours_sum_to_summary(worklog: Path):
    result = analyze(worklog)
    rows = [row for rows in result["daily_hours"].values() for row in rows]
    assert sum(row["cycles"] for row in rows) == result["summary"]["cycles"]
    assert sum(row["pieces"] for row in rows) == result["summary"]["pieces"]
    assert sum(row["cut_s"] for row in rows) == pytest.approx(result["summary"]["cut_hours"] * 3600)
    assert sorted({row["hour"] for row in rows}) == [7, 8]
    rows = result["daily_hours"]["2026-11-02"]
    assert [row["pieces"] for row in rows] == [5, 10]
    models = rows[1]["models"]
    assert models[0]["model"] == "UNNAMED (Chưa đặt tên)"
    assert models[0]["cycles"] == 1
    assert models[1]["model"] == "880V15 MD 8T"
    assert models[1]["cycles"] == 1


def test_generate_writes_all_artifacts(worklog: Path, tmp_path: Path):
    outdir = tmp_path / "reports"
    paths = generate(worklog, outdir, "TEST")
    for key in ("html", "excel", "json", "daily", "cycles", "models", "stops"):
        assert paths[key].exists() and paths[key].stat().st_size > 0
    html = paths["html"].read_text(encoding="utf-8")
    assert "TEST" in html
    assert "Phát hiện chính" in html
    assert "Giờ cắt theo ngày" in html
    assert "Tổng đôi" in html
    assert "Đôi/ca" in html
    assert DAY_SHIFT in html
    assert NIGHT_SHIFT in html
    assert '"pairs":2.5' in html
    assert 'data-day="2026-11-02"' in html
    assert "Đường tích lũy sản lượng" in html
    assert "So sánh ca &amp; ngày trong tuần" in html
    assert "aria-label=\"Pareto model theo sản lượng\"" in html
    assert 'class="cal-day active" data-day="2026-11-02"' in html
    assert "function hourChart(day, rows)" in html
    assert 'id="cal-year"' not in html
    assert 'id="cal-month"' in html
    assert 'data-month="2026-11"' in html
    assert '<option value="11">Tháng 11</option>' in html
    assert 'id="cal-empty"' in html
    assert "const DAY_HOURS" in html
    assert "ngày SX &gt;650 đôi" in html
    assert "12 giờ cắt liên tục" in html
    assert "8 giờ cắt liên tục" not in html
    assert "12h cắt liên tục" in html
    assert "8h cắt liên tục" not in html
    assert "Mã hàng" in html
    assert '"model":"880V15 MD 8T"' in html
    assert "{{" not in html
    import openpyxl

    workbook = openpyxl.load_workbook(paths["excel"], read_only=True)
    assert "DailyHours" in workbook.sheetnames
    summary_labels = [row[0].value for row in workbook["Summary"].iter_rows()]
    assert "Pairs per 12h pure cutting" in summary_labels
    assert "Pairs per 8h pure cutting" not in summary_labels
    workbook.close()
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["cycles"] == 4
    assert payload["pairs"] == payload["pieces"] / 2 == 10
    assert payload["pairs_per_cut_hour"] == 122.9


def test_render_report_html_returns_standalone_productivity_report(worklog: Path):
    html = render_report_html(worklog, "EM_06", "2026-11-02", "2026-11-02")
    assert "Báo cáo năng suất máy cắt" in html
    assert "Mã hàng" in html
    assert "2026-11-02" in html
    assert "{{" not in html


def test_pairs_use_four_pieces_only_for_days_over_650_pairs(tmp_path: Path):
    assert pair_divisor(1300) == 2
    assert pair_divisor(1301) == 4
    assert to_pairs(1400) == 350
    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    (root / "2026-11" / "2026-11-4.dat").write_bytes(_record(b"HIGH", "08:05:00", 1400, 60, "334.00"))
    (root / "2026-11" / "2026-11-5.dat").write_bytes(_record(b"EDGE", "08:05:00", 1300, 60, "334.00"))
    result = analyze(root)
    assert result["days"]["2026-11-04"].pairs == 350
    assert result["days"]["2026-11-05"].pairs == 650
    assert result["summary"]["pairs"] == 1000
    assert result["summary"]["pairs_per_active_day"] == 500
    assert sum(row["pairs"] for row in result["hourly"]) == 1000
    assert sum(row["pairs"] for row in result["shifts"]) == 1000
    assert sum(row["pairs"] for row in result["models"]) == 1000
    assert sum(row["pairs"] for row in result["weekly"]) == 1000


def test_machine_threshold_and_default_range():
    assert pair_threshold("EM_06") == 650
    assert pair_threshold("EM-07") == 650
    assert pair_threshold("TEST") == 650
    assert machine_date_range("EM_06") == (None, None)
    assert machine_date_range("EM-07") == ("2026-10-23", date.today().isoformat())


def test_em07_report_uses_650_threshold_and_default_start_date(tmp_path: Path):
    root = tmp_path / "WorkLog"
    (root / "2026-10").mkdir(parents=True)
    (root / "2026-11").mkdir(parents=True)
    (root / "2026-10" / "2026-10-22.dat").write_bytes(_record(b"OLD", "00:05:00", 1400, 60, "334.00"))
    (root / "2026-11" / "2026-11-4.dat").write_bytes(_record(b"EDGE", "08:05:00", 1200, 60, "334.00"))
    (root / "2026-11" / "2026-11-5.dat").write_bytes(_record(b"HIGH", "08:05:00", 1300, 60, "334.00"))
    start, end = machine_date_range("EM-07")
    result = analyze(root, pair_threshold("EM-07"), start, end)
    assert result["summary"]["pair_threshold"] == 650
    assert result["summary"]["start_date"] == "2026-10-23"
    assert "2026-10-22" not in result["days"]
    assert result["days"]["2026-11-04"].pairs == 600
    assert result["days"]["2026-11-05"].pairs == 650
    assert result["summary"]["pairs"] == 1250

    paths = generate(root, tmp_path / "reports", "EM-07")
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["cycles"] == 2
    assert payload["first_day"] == "2026-11-04"
    html = paths["html"].read_text(encoding="utf-8")
    assert "ngày SX &gt;650 đôi" in html
    assert "Lọc: <b>2026-10-23 →" in html
    import openpyxl

    workbook = openpyxl.load_workbook(paths["excel"], read_only=True)
    assert "Pairs (production day >650 => pieces / 4)" in [row[0].value for row in workbook["Summary"].iter_rows()]
    workbook.close()


def test_shifts_use_0710_and_1910_boundaries(tmp_path: Path):
    assert shift_label(7 * 3600 + 9 * 60) == NIGHT_SHIFT
    assert shift_label(7 * 3600 + 10 * 60) == DAY_SHIFT
    assert shift_label(19 * 3600 + 9 * 60) == DAY_SHIFT
    assert shift_label(19 * 3600 + 10 * 60) == NIGHT_SHIFT

    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    day = (
        _record(b"NIGHT", "07:00:00", 4, 60, "334.00")
        + _record(b"DAY", "07:11:00", 4, 60, "334.00")
        + _record(b"DAY", "19:09:00", 4, 60, "334.00")
        + _record(b"NIGHT", "19:11:00", 4, 60, "334.00")
    )
    (root / "2026-11" / "2026-11-4.dat").write_bytes(day)
    result = analyze(root)
    rows = {row["shift"]: row for row in result["shifts"]}
    assert rows[DAY_SHIFT]["cycles"] == 2
    assert rows[NIGHT_SHIFT]["cycles"] == 2
    assert rows[NIGHT_SHIFT]["active_days"] == 2
    assert rows[DAY_SHIFT]["active_days"] == 1


def test_night_records_before_0710_belong_to_previous_production_day(tmp_path: Path):
    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    (root / "2026-11" / "2026-11-4.dat").write_bytes(_record(b"NIGHT", "23:30:00", 10, 600, "334.00"))
    (root / "2026-11" / "2026-11-5.dat").write_bytes(_record(b"NIGHT", "00:20:00", 20, 600, "334.00"))
    result = analyze(root)
    stats = result["days"]["2026-11-04"]
    assert stats.cycles == 2
    assert stats.pieces == 30
    assert stats.first == "23:30:00"
    assert stats.last == "00:20:00(+1)"
    assert stats.gaps[0].seconds == 2400
    assert stats.gaps[0].start == "23:30:00"
    assert stats.gaps[0].end == "00:10:00(+1)"
    assert stats.gaps[0].start_at == "2026-11-04 23:30:00"
    assert stats.gaps[0].end_at == "2026-11-05 00:10:00"
    assert [row["hour"] for row in result["daily_hours"]["2026-11-04"]] == [23, 0]


def test_production_day_and_hour_boundaries():
    assert production_day("2026-11-04", 7 * 3600 + 9 * 60) == "2026-11-03"
    assert production_day("2026-11-04", 7 * 3600 + 10 * 60) == "2026-11-04"
    assert production_hour(7 * 3600 + 9 * 60) == 23
    assert production_hour(7 * 3600 + 10 * 60) == 0


def test_report_windows_filter_by_clock(tmp_path: Path):
    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    (root / "2026-11" / "2026-11-2.dat").write_bytes(
        _record(b"A", "08:00:00", 1, 10, "334.00")
        + _record(b"B", "17:00:00", 2, 10, "334.00")
        + _record(b"C", "20:00:00", 4, 10, "334.00")
    )
    assert analyze(root)["summary"]["pieces"] == 7
    assert analyze(root, window="admin")["summary"]["pieces"] == 1
    two_shifts = analyze(root, window="two_shifts")
    assert two_shifts["summary"]["window"] == "two_shifts"
    assert two_shifts["summary"]["pieces"] == 7
    assert {row["shift"]: row["pieces"] for row in two_shifts["shifts"]} == {
        DAY_SHIFT: 3,
        NIGHT_SHIFT: 4,
    }


def test_report_windows_keep_production_day_pair_divisor(tmp_path: Path):
    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    (root / "2026-11" / "2026-11-2.dat").write_bytes(
        _record(b"A", "08:00:00", 800, 60, "334.00")
        + _record(b"B", "20:00:00", 600, 60, "334.00")
    )
    admin = analyze(root, window="admin")
    assert admin["summary"]["window"] == "admin"
    assert admin["summary"]["pieces"] == 800
    assert admin["summary"]["pairs"] == 200.0
    assert admin["days"]["2026-11-02"].pairs == 200.0
    assert admin["weekly"][0]["pairs"] == 200.0


def test_three_shifts_use_0600_1400_2200_boundaries(tmp_path: Path):
    assert shift_label(5 * 3600 + 59 * 60 + 59, THREE_SHIFTS) == "Ca 3 22:00-06:00"
    assert shift_label(6 * 3600, THREE_SHIFTS) == "Ca 1 06:00-14:00"
    assert shift_label(13 * 3600 + 59 * 60 + 59, THREE_SHIFTS) == "Ca 1 06:00-14:00"
    assert shift_label(14 * 3600, THREE_SHIFTS) == "Ca 2 14:00-22:00"
    assert shift_label(21 * 3600 + 59 * 60 + 59, THREE_SHIFTS) == "Ca 2 14:00-22:00"
    assert shift_label(22 * 3600, THREE_SHIFTS) == "Ca 3 22:00-06:00"

    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    (root / "2026-11" / "2026-11-2.dat").write_bytes(
        _record(b"S1", "08:00:00", 10, 60, "334.00")
        + _record(b"S2", "15:00:00", 20, 60, "334.00")
        + _record(b"S3", "23:00:00", 30, 60, "334.00")
    )
    (root / "2026-11" / "2026-11-3.dat").write_bytes(
        _record(b"S3_AM", "05:30:00", 5, 60, "334.00")
        + _record(b"S1_EARLY", "06:30:00", 7, 60, "334.00")
    )
    rows = {row["shift"]: row for row in analyze(root)["three_shifts"]}
    assert list(rows) == ["Ca 1 06:00-14:00", "Ca 2 14:00-22:00", "Ca 3 22:00-06:00"]
    assert rows["Ca 1 06:00-14:00"]["pieces"] == 17
    assert rows["Ca 2 14:00-22:00"]["pieces"] == 20
    assert rows["Ca 3 22:00-06:00"]["pieces"] == 35

    daily_3 = analyze(root)["daily_three_shifts"]["2026-11-02"]
    assert [row["shift"] for row in daily_3] == [
        "Ca 1 06:00-14:00",
        "Ca 2 14:00-22:00",
        "Ca 3 22:00-06:00",
    ]
    assert [row["pieces"] for row in daily_3] == [17, 20, 35]
    assert daily_3[0]["window_s"] == 120.0
