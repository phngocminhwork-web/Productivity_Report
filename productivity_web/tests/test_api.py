import sqlite3

from productivity_web.app import create_app


def test_root_renders_new_productivity_site(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Productivity // EM Data" in response.text
    assert 'id="reportRoot"' in response.text
    assert 'data-view="overview"' in response.text
    assert 'data-view="daily"' in response.text
    assert 'data-view="stop"' in response.text
    assert 'data-view="model"' in response.text
    assert "Sản lượng" in response.text
    assert 'data-view="hourly"' not in response.text
    assert 'data-view="trend"' not in response.text
    assert 'value="overtime"' not in response.text
    assert "iframe" not in response.text


def test_machines_endpoint_lists_only_connected_machines(client, worklog):
    payload = client.get("/api/machines").json()
    assert payload["connected"] == 4
    em06 = next(item for item in payload["items"] if item["id"] == "EM_06")
    assert em06["source"] == "20261127_EM06"
    assert em06["status"] == "live"
    assert em06["group"] == "Cắt · EM"


def test_machines_endpoint_lists_all_machine_groups(client, worklog):
    payload = client.get("/api/machines").json()
    ids = [item["id"] for item in payload["items"]]
    assert ids == (
        [f"EM_{index:02d}" for index in range(1, 11)]
        + [f"AM_{index:02d}" for index in range(1, 4)]
        + [f"LP_{index:02d}" for index in range(1, 6)]
        + [f"ATOM_{index:02d}" for index in range(1, 14)]
    )
    assert {item["group"] for item in payload["items"]} == {"Cắt · EM", "Cắt · ATOM", "Auto Marking", "Laser Punching"}


def test_atom_machines_listed_and_normalized(client, worklog):
    machines_payload = client.get("/api/machines").json()
    atom_items = [item for item in machines_payload["items"] if item["id"].startswith("ATOM_")]
    assert [item["id"] for item in atom_items] == [f"ATOM_{index:02d}" for index in range(1, 14)]
    assert atom_items[0]["name"] == "ATOM 01"
    assert all(item["group"] == "Cắt · ATOM" for item in atom_items)
    assert all(item["process"] == "cutting" for item in atom_items)

    response = client.get("/api/report", params={"machine": "ATOM02"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["machine"]["id"] == "ATOM_02"
    assert payload["machine"]["name"] == "ATOM 02"


def test_report_endpoint_returns_empty_payload_for_machine_without_worklog(client, worklog):
    response = client.get("/api/report", params={"machine": "LP01"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["machine"]["id"] == "LP_01"
    assert payload["machine"]["source"] == "LP_01"
    assert payload["kpis"]["pieces"] == 0
    assert payload["daily"] == []
    assert payload["gaps_by_day"] == {}


def test_report_endpoint_returns_auto_marking_data(client, worklog):
    response = client.get("/api/report", params={"machine": "AM03"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["machine"]["id"] == "AM_03"
    assert payload["machine"]["name"] == "Auto Marking 03"
    assert payload["machine"]["source"] == "Auto_Marking_B03/ErrLog"
    assert payload["machine"]["process"] == "marking"
    assert payload["kpis"]["pieces"] > 0
    assert payload["kpis"]["cut_hours"] > 0
    assert payload["daily"]
    assert payload["daily_hours"]
    assert payload["gaps_by_day"]
    gap = next(gap for gaps in payload["gaps_by_day"].values() for gap in gaps)
    assert gap["seconds"] >= 180
    assert gap["minutes"] >= 3
    assert {"start_at", "end_at", "prev_model", "next_model", "changeover"}.issubset(gap)


def test_report_endpoint_returns_auto_marking_01_data(client, worklog):
    payload = client.get("/api/report", params={"machine": "AM01"}).json()
    assert payload["machine"]["id"] == "AM_01"
    assert payload["machine"]["name"] == "Auto Marking 01"
    assert payload["machine"]["source"] == "Auto_Marking _A01/ErrLog"
    assert payload["machine"]["process"] == "marking"
    assert payload["kpis"]["pieces"] > 0
    assert payload["kpis"]["pairs"] == 0.0
    assert payload["daily_hours"]
    assert payload["gaps_by_day"]


def test_report_endpoint_handles_auto_marking_null_times(client, tmp_path):
    db_path = tmp_path / "AutoMarking 01.db"
    with sqlite3.connect(db_path) as con:
        con.execute("CREATE TABLE fact_daily (report_date, cut_s, on_s, output_qty)")
        con.execute("CREATE TABLE fact_hourly (report_date, hour, output_qty)")
        con.execute("INSERT INTO fact_daily VALUES ('2026-12-08', NULL, NULL, 40)")
        con.execute("INSERT INTO fact_hourly VALUES ('2026-12-08', 7, 40)")
    response = client.get("/api/report", params={"machine": "AM01"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["kpis"]["pieces"] == 40
    assert payload["daily"][0]["cut_h"] == 0


def test_report_endpoint_returns_auto_marking_02_data(client, worklog):
    payload = client.get("/api/report", params={"machine": "AM02"}).json()
    assert payload["machine"]["id"] == "AM_02"
    assert payload["machine"]["name"] == "Auto Marking 02"
    assert payload["machine"]["source"] == "Auo_Marking _A02/ErrLog"
    assert payload["machine"]["process"] == "marking"
    assert payload["kpis"]["pieces"] > 0
    assert payload["kpis"]["pairs"] == 0.0
    assert payload["daily_hours"]
    assert payload["gaps_by_day"]


def test_report_endpoint_returns_structured_json(client, worklog):
    response = client.get(
        "/api/report",
        params={"machine": "EM06", "start": "2026-11-02", "end": "2026-11-02"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["machine"]["id"] == "EM_06"
    assert payload["machine"]["name"] == "EM 06"
    assert payload["period"]["first_day"] == "2026-11-02"
    assert payload["kpis"]["pieces"] == 14
    assert payload["daily"][0]["date"] == "2026-11-02"
    rows = payload["daily_hours"]["2026-11-02"]
    assert [row["hour"] for row in rows] == [7, 0]
    assert rows[0]["models"][0]["model"] == "MODEL A"
    assert rows[1]["models"][0]["model"] == "MODEL B"
    gap = payload["gaps_by_day"]["2026-11-02"][0]
    assert gap["start_at"].startswith("2026-11-02 ")
    assert gap["end_at"] == "2026-11-03 00:19:00"
    assert gap["minutes"] == round(gap["seconds"] / 60)
    assert {"prev_model", "next_model", "changeover"}.issubset(gap)
    assert "cycles" not in payload


def test_report_endpoint_prefers_db_when_available(client, tmp_path):
    db_path = tmp_path / "EM_06.db"
    with sqlite3.connect(db_path) as con:
        con.execute(
            """CREATE TABLE cycles (
                machine, day, file_day, seq, record_time, record_second,
                model_raw, model, mode, pieces, cut_s, feed_mm, parts, flags, pairs
            )"""
        )
        con.execute(
            "INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "EM_06", "2026-12-05", "2026-12-05", 1, "07:15:00", 26100,
                "MODEL A", "MODEL A", "1", 5, 60, 334, "[]", "[]", 0,
            ),
        )
    payload = client.get(
        "/api/report",
        params={"machine": "EM_06", "start": "2026-12-05", "end": "2026-12-05"},
    ).json()
    assert payload["kpis"]["pieces"] == 5
    assert payload["daily"][0]["date"] == "2026-12-05"


def test_shift_csv_download(client, tmp_path):
    assert client.get("/bao_cao_ca.csv").status_code == 404
    (tmp_path / "bao_cao_ca.csv").write_text("may,ngay,ca\nEM_06,2026-11-02,Ca 1\n", encoding="utf-8-sig")
    response = client.get("/bao_cao_ca.csv")
    assert response.status_code == 200
    assert response.text.lstrip("\ufeff").startswith("may,ngay,ca")
    assert "EM_06,2026-11-02,Ca 1" in response.text


def test_report_endpoint_rejects_unknown_machine(client):
    response = client.get("/api/report", params={"machine": "EM_99"})
    assert response.status_code == 400


def test_report_endpoint_rejects_bad_date(client):
    response = client.get("/api/report", params={"machine": "EM_06", "start": "02-11-2026"})
    assert response.status_code == 400


def test_report_endpoint_honors_window(client, worklog):
    full = client.get("/api/report", params={"machine": "EM06", "window": "full"}).json()
    two_shifts = client.get("/api/report", params={"machine": "EM06", "window": "two_shifts"}).json()
    admin = client.get("/api/report", params={"machine": "EM06", "window": "admin"}).json()
    assert full["period"]["window"] == "full"
    assert two_shifts["period"]["window"] == "two_shifts"
    assert admin["period"]["window"] == "admin"
    assert full["kpis"]["pieces"] == 14
    assert two_shifts["kpis"]["pieces"] == 14
    assert admin["kpis"]["pieces"] == 10
    assert [row["hour"] for row in admin["daily_hours"]["2026-11-02"]] == [7]
    assert admin["gaps_by_day"] == {}
    assert {row["shift"]: row["pieces"] for row in two_shifts["shifts"]} == {
        "Ngày 07:10-19:10": 10,
        "Đêm 19:10-07:10": 4,
    }
    assert {row["shift"]: row["pieces"] for row in two_shifts["daily_shifts"]["2026-11-02"]} == {
        "Ngày 07:10-19:10": 10,
        "Đêm 19:10-07:10": 4,
    }
    assert {row["shift"]: row["pieces"] for row in full["daily_shifts_3"]["2026-11-02"]} == {
        "Ca 1 06:00-14:00": 10,
        "Ca 3 22:00-06:00": 4,
    }
    shifts_3 = {row["shift"]: row["pieces"] for row in full["shifts_3"]}
    assert shifts_3 == {
        "Ca 1 06:00-14:00": 10,
        "Ca 2 14:00-22:00": 0,
        "Ca 3 22:00-06:00": 4,
    }


def test_report_endpoint_returns_empty_payload_when_window_has_no_records(client, tmp_path):
    folder = tmp_path / "20261127_EM06" / "WorkLog" / "2026-11"
    folder.mkdir(parents=True)
    night_only = (
        b"Detail\t" + b'{"data":[["R",4]]}'
        + b"\tFeedLength\t334\tFileName\tMODEL B"
        + b"\tRecordTime\t21:00:00\tWorkCount\t4"
        + b"\tWorkMode\t1\tWorkTime\t60\t\t\r\n"
    )
    (folder / "2026-11-2.dat").write_bytes(night_only)
    response = client.get("/api/report", params={"machine": "EM06", "window": "admin"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["period"]["window"] == "admin"
    assert payload["kpis"]["pieces"] == 0
    assert payload["daily"] == []


def test_report_endpoint_rejects_unknown_window(client):
    response = client.get("/api/report", params={"machine": "EM06", "window": "bad"})
    assert response.status_code == 400


def test_auto_marking_includes_latest_days_and_supports_filters(client):
    full = client.get("/api/report", params={"machine": "AM01"}).json()
    assert full["period"]["last_day"] == "2026-12-08"
    assert len(full["shifts_3"]) == 3
    assert "2026-12-07" in full["daily_shifts_3"]
    assert "2026-12-08" in full["daily_shifts"]

    filtered = client.get(
        "/api/report",
        params={"machine": "AM01", "start": "2026-12-02", "end": "2026-12-03", "window": "admin"},
    )
    assert filtered.status_code == 200
    f_payload = filtered.json()
    assert f_payload["period"]["window"] == "admin"
    assert [row["date"] for row in f_payload["daily"]] == ["2026-12-02", "2026-12-03"]
    assert f_payload["kpis"]["pieces"] == 930

    empty = client.get(
        "/api/report",
        params={"machine": "AM01", "start": "2020-01-01", "end": "2020-01-02"},
    )
    assert empty.status_code == 200
    assert empty.json()["kpis"]["pieces"] == 0
    assert empty.json()["daily"] == []


def test_find_db_prefers_component_db(tmp_path):
    from productivity_web.app import _find_db

    for name, table in (("EM_06.db", "cycles"), ("EM_06_Component.db", "done_info")):
        con = sqlite3.connect(tmp_path / name)
        con.execute(f"CREATE TABLE {table} (id INTEGER)")
        con.close()

    assert _find_db(tmp_path, "EM_06") == tmp_path / "EM_06_Component.db"
