from app.sources import as_int, calc_metrics, classify_event, normalize_date, parse_tab_line


def test_normalize_date_handles_short_month():
    assert normalize_date("2026-11-8") == "2026-11-08"
    assert normalize_date("2026/11/21T00:00:11") == "2026-11-21"
    assert normalize_date("bad") is None


def test_calc_metrics():
    availability, performance, quality, oee = calc_metrics(1800, 3600, 1800, 120, 90, 10)
    assert availability == 0.5
    assert performance == 0.5
    assert quality == 0.9
    assert oee == 0.225


def test_parse_tab_line():
    parsed = parse_tab_line("RecordTime\t01:02:03\tWorkCount\t7\tFileName\tjob.dat")
    assert parsed == {"RecordTime": "01:02:03", "WorkCount": "7", "FileName": "job.dat"}


def test_classify_event():
    assert classify_event("停止加工") == "STOP"
    assert classify_event("开始加工") == "CUT"
    assert classify_event("加载图形文件[A.bmp]") == "JOB_LOAD"
    assert classify_event("Edit model") == "INFO"


def test_as_int():
    assert as_int("12") == 12
    assert as_int("12.9") == 12
    assert as_int("") is None
