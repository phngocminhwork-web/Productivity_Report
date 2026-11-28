from app.analytics import cycle_benchmarks, split_performance_loss


def test_cycle_benchmarks_uses_fastest_decile_and_ignores_invalid_rows():
    rows = [
        {"machine": "EM_08", "cut_s": 50, "output_qty": 10},
        {"machine": "EM_08", "cut_s": 50, "output_qty": 10},
        {"machine": "EM_08", "cut_s": 100, "output_qty": 10},
        {"machine": "EM_08", "cut_s": 200, "output_qty": 10},
        {"machine": "EM_08", "cut_s": 1000, "output_qty": 10},
        {"machine": "EM_08", "cut_s": -10, "output_qty": 1},
        {"machine": "EM_08", "cut_s": 10, "output_qty": 0},
        {"machine": "EM_08", "cut_s": 1, "output_qty": 100},
    ]

    assert cycle_benchmarks(rows) == {"EM_08": 5.0}


def test_cycle_benchmarks_uses_nearest_rank_percentile():
    rows = [{"machine": "EM_08", "cut_s": value, "output_qty": 1} for value in range(1, 11)]
    rows.append({"machine": "EM_08", "cut_s": 1000, "output_qty": 1})

    assert cycle_benchmarks(rows) == {"EM_08": 2.0}


def test_setup_wait_excludes_cutting_time():
    rows = [{"machine": "EM_08", "on_s": 200, "cut_s": 80, "output_qty": 10}]

    result = split_performance_loss(rows, {"EM_08": 8.0})[0]

    assert result["setup_wait_s"] == 120.0


def test_speed_loss_uses_benchmark_cycle():
    rows = [{"machine": "EM_08", "on_s": 300, "cut_s": 150, "output_qty": 10}]

    result = split_performance_loss(rows, {"EM_08": 8.0})[0]

    assert result["speed_loss_s"] == 70.0


def test_speed_loss_keeps_raw_cutting_time_when_cut_exceeds_on():
    rows = [{"machine": "EM_08", "on_s": 5013, "cut_s": 22020, "output_qty": 1210}]

    result = split_performance_loss(rows, {"EM_08": 7.289})[0]

    assert result["speed_loss_s"] == 13200.3
    assert result["data_quality_issue"] is True


def test_split_handles_missing_and_negative_values():
    rows = [
        {"machine": "EM_08", "on_s": None, "cut_s": None, "output_qty": None},
        {"machine": "EM_08", "on_s": -5, "cut_s": 10, "output_qty": 1},
        {"machine": "EM_08", "on_s": 100, "cut_s": -3, "output_qty": 1},
    ]

    result = split_performance_loss(rows, {"EM_08": 5.0})

    assert result[0]["setup_wait_s"] is None
    assert result[1]["setup_wait_s"] is None
    assert result[2]["setup_wait_s"] == 100.0
    assert result[2]["speed_loss_s"] == 0.0
