import json
from pathlib import Path

import pytest

from worklog_analysis.analyzer import DAY_SHIFT, NIGHT_SHIFT
from worklog_analysis.shift_report import build_insights, build_shift_metrics, generate

GBK_MODE = "模板加工".encode("gb18030")


def _record(name: bytes, time: str, pieces: int, cut_s: int) -> bytes:
    detail = {"ModelLib": "", "WorkMode": 1, "data": [["R", pieces]]}
    return (
        b"Detail\t" + json.dumps(detail).encode()
        + b"\tFeedLength\t334.00"
        + b"\tFileName\t" + name
        + b"\tRecordTime\t" + time.encode()
        + b"\tWorkCount\t" + str(pieces).encode()
        + b"\tWorkMode\t" + GBK_MODE
        + b"\tWorkTime\t" + str(cut_s).encode()
        + b"\t\r\n"
    )


def _worklog(tmp_path: Path) -> Path:
    root = tmp_path / "WorkLog"
    (root / "2026-11").mkdir(parents=True)
    (root / "2026-11" / "2026-11-4.dat").write_bytes(
        _record(b"DAY", "07:11:00", 100, 600) + _record(b"NIGHT", "19:11:00", 200, 1200)
    )
    (root / "2026-11" / "2026-11-5.dat").write_bytes(
        _record(b"DAY", "07:11:00", 300, 1800) + _record(b"NIGHT", "19:11:00", 400, 2400)
    )
    return root


def test_build_shift_metrics_groups_by_0710_and_1910(tmp_path: Path):
    from worklog_analysis.analyzer import analyze

    data = analyze(_worklog(tmp_path))
    metrics = build_shift_metrics(data, "EM-06")

    day = metrics["shifts"][DAY_SHIFT]
    night = metrics["shifts"][NIGHT_SHIFT]
    assert day["cycles"] == 2
    assert night["cycles"] == 2
    assert day["pieces"] == 400
    assert night["pieces"] == 600
    assert day["cut_hours"] == pytest.approx(2400 / 3600)
    assert night["cut_hours"] == pytest.approx(1.0)
    assert day["share_pieces_pct"] == pytest.approx(40.0)
    assert night["share_pairs_pct"] == pytest.approx(60.0)
    assert metrics["comparison"]["night_minus_day_cut_hours"] == pytest.approx(1 / 3)


def test_build_insights_flags_night_longer_but_less_output():
    metrics = {
        "shifts": {
        DAY_SHIFT: {"active_days": 29, "pieces": 1000, "pairs": 500, "cut_hours": 1.0, "pieces_per_cut_hour": 1000},
        NIGHT_SHIFT: {"active_days": 27, "pieces": 800, "pairs": 400, "cut_hours": 2.0, "pieces_per_cut_hour": 400},
        },
        "comparison": {"night_minus_day_cut_hours": 1.0},
    }
    insights = build_insights(metrics)
    assert any("ca đêm cắt nhiều hơn" in text.lower() for text in insights)
    assert any("hiệu suất ca đêm" in text for text in insights)
    assert any("chạy ít hơn 2 ca" in text for text in insights)


def test_generate_writes_combined_html_for_both_machines(tmp_path: Path):
    worklog = _worklog(tmp_path)
    out = tmp_path / "reports" / "shift_comparison.html"

    generate([("EM-06", worklog), ("EM-07", worklog)], out)

    html = out.read_text(encoding="utf-8")
    assert "So sánh ca ngày / ca đêm" in html
    assert "EM-06" in html
    assert "EM-07" in html
    assert DAY_SHIFT in html
    assert NIGHT_SHIFT in html
    assert "NaN" not in html
    assert "07:10–19:10" in html
    assert "19:10–07:10" in html
