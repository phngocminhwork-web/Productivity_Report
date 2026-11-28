from fastapi.testclient import TestClient

from app.analytics import previous_range
from app.db import connect, log_ingest, upsert_daily
from app.main import app


def test_previous_range_shifts_window():
    assert previous_range("2026-11-15", "2026-11-21") == ("2026-11-08", "2026-11-14")
    assert previous_range(None, "2026-11-21") == (None, None)


def test_api_returns_daily_rows():
    row = {
        "machine": "EM_06",
        "cut_type": "vamp",
        "report_date": "2026-11-21",
        "cut_s": 1068,
        "stop_s": 2533,
        "on_s": 3601,
        "plan_min": 60,
        "output_qty": 71,
        "good_qty": 71,
        "bad_qty": 0,
        "gbos_files": 0,
        "availability": 1.0,
        "performance": 0.297,
        "quality": 1.0,
        "oee": 0.297,
        "source": "test",
        "notes": "sample",
    }
    with connect() as con:
        upsert_daily(con, [row])
    with TestClient(app) as client:
        response = client.get("/api/daily", params={"machine": "EM_06"})
        assert response.status_code == 200
        payload = response.json()
        assert len(payload) == 1
        assert payload[0]["report_date"] == "2026-11-21"
        assert payload[0]["cut_s"] == 1068
        assert payload[0]["setup_wait_pct"] is not None
        assert payload[0]["speed_loss_pct"] is not None


def test_health_reports_last_ingest():
    with connect() as con:
        log_ingest(con, "test", "2026-11-23T10:00:00", "2026-11-23T10:00:01", 1, "ok", "done")
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        payload = response.json()
        assert payload["last_ingest"]["status"] == "ok"
        assert payload["daily_rows"] >= 1


def test_dashboard_and_html_export():
    with TestClient(app) as client:
        dashboard = client.get("/")
        assert dashboard.status_code == 200
        assert "EM Productivity Dashboard" in dashboard.text
        assert "Work schedule" in dashboard.text
        assert "Progress tracking" in dashboard.text
        assert "Notifications" in dashboard.text
        assert "Performance insights" in dashboard.text
        export = client.get("/export/html")
        assert export.status_code == 200
        assert "EM Productivity Report" in export.text


def test_oee_dashboard_html():
    with TestClient(app) as client:
        response = client.get("/oee")
        assert response.status_code == 200
        assert "EM OEE Tracking" in response.text
        assert "Availability" in response.text
        assert "Loss Pareto" in response.text
        assert "Performance loss split" in response.text
        assert "Setup / wait / idle" in response.text
        assert "Speed loss" in response.text
        assert "Live machines" in response.text
        assert "Energy calculator" in response.text
        assert "Energy board" in response.text
        assert "Estimated power and energy from machine configuration, not meter readings" in response.text
        assert "ESTIMATE · NO METER" in response.text
        assert "data-energy-table" in response.text
        assert 'data-view="energy"' in response.text
        assert 'data-view-panel="energy"' in response.text
        assert 'id="crumbView"' in response.text
        assert "Information needed" in response.text
        assert "Requirements alignment" in response.text
        assert "1 ready · 4 partial · 2 awaiting input" in response.text
        assert response.text.count('class="req-card"') == 7
        assert response.text.count('<span class="req-status" data-status="Partial">') == 4
        assert response.text.count('<span class="req-status" data-status="Awaiting input">') == 2
        assert "Day 06:00–22:00" in response.text
        assert "Night 22:00–06:00" in response.text
        assert "prior-week baseline" in response.text
        assert "AWAITING INPUT" in response.text
        assert "用電看板" not in response.text
        assert "CHỜ BỔ SUNG" not in response.text


def test_machines_api_returns_live_telemetry():
    with TestClient(app) as client:
        response = client.get("/api/machines")
        assert response.status_code == 200
        payload = response.json()
        codes = {item["machine"] for item in payload}
        assert {"EM_04", "EM_06", "EM_07", "EM_08"}.issubset(codes)
        for item in payload:
            assert item["status"] in {"running", "stopped", "idle", "offline", "no_data"}
            assert "info" in item
            assert not any("Chưa đặt tên" in str(value) for value in item["info"].values())
            assert "technical" in item
            assert "energy" in item
            assert item["energy"]["has_live_measurement"] is False
