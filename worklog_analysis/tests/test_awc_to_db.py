import sqlite3
from pathlib import Path

from worklog_analysis.analyzer import analyze, load_cycles_db, pair_threshold
from worklog_analysis.awc_to_db import convert_awc_db


def test_convert_awc_db_matches_cycles_schema_and_layers(tmp_path: Path):
    src_db = tmp_path / "MachineInfo.db"
    with sqlite3.connect(src_db) as con:
        con.execute(
            """
            CREATE TABLE cuttime_info (
                id INTEGER PRIMARY KEY, passSeconds INTEGER, startTime TEXT, info_date TEXT, is_send TEXT
            )
            """
        )
        con.execute(
            """
            CREATE TABLE done_info (
                id INTEGER PRIMARY KEY, task_name TEXT, xingti_name TEXT, part_name BLOB,
                part_no TEXT, size TEXT, layer TEXT, done_cnt TEXT,
                done_usedseconds TEXT, done_cutedlength TEXT, done_badcnt TEXT,
                info_date TEXT, info_time TEXT, is_send TEXT
            )
            """
        )
        # Session 1: 2026-12-08 00:53:13 + 319s = 00:58:32 (belongs to production day 2026-12-07)
        con.execute(
            "INSERT INTO cuttime_info VALUES (1, 319, '2026-12-08 00:53:13', '2026-12-08', '1')"
        )
        # Session 2: 2026-12-08 08:00:00 + 200s = 08:03:20 (production day 2026-12-08)
        con.execute(
            "INSERT INTO cuttime_info VALUES (2, 200, '2026-12-08 08:00:00', '2026-12-08', '1')"
        )
        con.execute(
            "INSERT INTO done_info VALUES (1, 'T1', 'a', ?, '1', '10', '2', '30', '3', '500', '0', '2026-12-08', '2026-12-08 00:58:22', '1')",
            ("WB_8_8T".encode("utf-8"),),
        )
        con.execute(
            "INSERT INTO done_info VALUES (2, 'T1', 'a', ?, '2', '10', '3', '10', '2', '300', '0', '2026-12-08', '2026-12-08 00:58:32', '1')",
            ("FOXWIN12".encode("gb18030"),),
        )
        con.execute(
            "INSERT INTO done_info VALUES (3, 'T2', 'a', ?, '3', '11', '1', '50', '4', '400', '0', '2026-12-08', '2026-12-08 08:03:20', '1')",
            ("??TPU".encode("utf-8"),),
        )

    out_db = tmp_path / "EM_02.db"
    count = convert_awc_db(src_db, out_db, machine="EM_02")
    assert count == 3

    threshold = pair_threshold("EM_02")
    assert threshold == 0

    cycles = load_cycles_db(out_db, threshold, "EM_02")
    assert len(cycles) == 3
    assert [c.day for c in cycles] == ["2026-12-07", "2026-12-07", "2026-12-08"]
    assert [c.pieces for c in cycles] == [60, 30, 50]  # 30*2, 10*3, 50*1
    assert all(c.pairs == 0.0 for c in cycles)
    assert [c.model for c in cycles] == ["WB_8_8T", "FOXWIN12", "??TPU"]
    assert sum(c.cut_s for c in cycles[:2]) == 319.0
    assert cycles[2].cut_s == 200.0

    report = analyze(tmp_path, threshold=threshold, db_path=out_db, machine="EM_02")
    assert report["summary"]["pieces"] == 140
    assert report["summary"]["pairs"] == 0.0
    assert report["days"]["2026-12-07"].pieces == 90
    assert report["days"]["2026-12-08"].pieces == 50


def test_direct_awc_db_scales_unmatched_cut_time_and_zeros_feed(tmp_path: Path):
    from worklog_analysis.report import build_report_data

    src_db = tmp_path / "EM_02.db"
    with sqlite3.connect(src_db) as con:
        con.execute("CREATE TABLE cuttime_info (id INTEGER PRIMARY KEY, passSeconds INTEGER, startTime TEXT, info_date TEXT, is_send TEXT)")
        con.execute(
            "CREATE TABLE done_info (id INTEGER PRIMARY KEY, task_name TEXT, xingti_name TEXT, part_name TEXT, part_no TEXT, size TEXT, layer TEXT, done_cnt TEXT, done_usedseconds TEXT, done_cutedlength TEXT, done_badcnt TEXT, info_date TEXT, info_time TEXT, is_send TEXT)"
        )
        con.execute("INSERT INTO done_info VALUES (1, 'T1', 'a', 'TPU', '513', '10', '2', '100', '3', '9999', '0', '2026-12-09', '2026-12-09 09:00:00', '1')")
        con.execute("INSERT INTO done_info VALUES (2, 'T1', 'a', 'TPU', '513', '10', '1', '20', '3', '9999', '0', '2026-12-09', '2026-12-09 20:00:00', '1')")

    payload = build_report_data(tmp_path, machine="EM_02", db_path=src_db)
    assert payload["kpis"]["pieces"] == 220
    assert payload["kpis"]["feed_m"] == 0.0
    # 100*3 + 20*3 = 360s = 0.1h when cuttime_info is empty
    assert payload["kpis"]["cut_hours"] == 0.1

    admin = build_report_data(tmp_path, machine="EM_02", window="admin", db_path=src_db)
    assert admin["kpis"]["pieces"] == 200
