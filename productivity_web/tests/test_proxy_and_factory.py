import io
import json
import sqlite3
import urllib.error
import urllib.request

from fastapi.testclient import TestClient

from productivity_web.app import create_app


def _create_sample_db(db_path):
    con = sqlite3.connect(db_path)
    con.execute(
        """
        CREATE TABLE cycles (
            machine TEXT,
            day TEXT,
            file_day TEXT,
            seq INTEGER,
            record_time TEXT,
            record_second INTEGER,
            model_raw TEXT,
            model TEXT,
            mode TEXT,
            pieces REAL,
            cut_s REAL,
            feed_mm REAL,
            parts TEXT,
            flags TEXT
        )
        """
    )
    con.execute(
        "INSERT INTO cycles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("EM_06", "2026-12-01", "2026-12-01", 1, "08:00:00", 28800, "M1", "M1", "AUTO", 10.0, 20.0, 100.0, "[]", "[]"),
    )
    con.commit()
    con.close()


def test_factory_server_requires_api_key_when_configured(tmp_path, monkeypatch):
    monkeypatch.delenv("FACTORY_API_URL", raising=False)
    monkeypatch.setenv("FACTORY_API_KEY", "secret-123")
    client = TestClient(create_app(tmp_path))

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/machines").status_code == 401
    assert client.get("/api/report", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/machines", headers={"X-API-Key": "secret-123"}).status_code == 200


def test_factory_server_finds_compact_db_name_and_reads_ro(tmp_path, monkeypatch):
    monkeypatch.delenv("FACTORY_API_URL", raising=False)
    monkeypatch.delenv("FACTORY_API_KEY", raising=False)
    _create_sample_db(tmp_path / "EM06.db")
    client = TestClient(create_app(tmp_path))

    res = client.get("/api/report", params={"machine": "EM_06"})
    assert res.status_code == 200
    payload = res.json()
    assert payload["kpis"]["pieces"] == 10
    assert payload["synced_at"] is not None


def test_unrelated_db_without_cycles_table_is_ignored(tmp_path, monkeypatch):
    monkeypatch.delenv("FACTORY_API_URL", raising=False)
    monkeypatch.delenv("FACTORY_API_KEY", raising=False)
    con = sqlite3.connect(tmp_path / "EM06.db")
    con.execute("CREATE TABLE other_table (id INTEGER)")
    con.commit()
    con.close()
    client = TestClient(create_app(tmp_path))

    res = client.get("/api/report", params={"machine": "EM_06"})
    assert res.status_code == 200
    assert res.json()["kpis"]["pieces"] == 0


def test_factory_server_reads_automarking_db_when_present(tmp_path, monkeypatch):
    monkeypatch.delenv("FACTORY_API_URL", raising=False)
    monkeypatch.delenv("FACTORY_API_KEY", raising=False)
    con = sqlite3.connect(tmp_path / "Auto Marking 02.db")
    con.execute("CREATE TABLE fact_daily (machine TEXT, cut_type TEXT, report_date TEXT, cut_s INTEGER, stop_s INTEGER, on_s INTEGER, plan_min INTEGER, output_qty REAL)")
    con.execute("CREATE TABLE fact_hourly (machine TEXT, cut_type TEXT, report_date TEXT, hour INTEGER, output_qty REAL)")
    con.execute("INSERT INTO fact_daily VALUES ('Auto Marking 02', 'marking', '2026-12-07', 3600, 3600, 7200, 960, 50.0)")
    con.execute("INSERT INTO fact_hourly VALUES ('Auto Marking 02', 'marking', '2026-12-07', 8, 30.0)")
    con.execute("INSERT INTO fact_hourly VALUES ('Auto Marking 02', 'marking', '2026-12-07', 20, 20.0)")
    con.commit()
    con.close()
    client = TestClient(create_app(tmp_path))

    full = client.get("/api/report", params={"machine": "AM_02", "start": "2026-12-07", "end": "2026-12-07"}).json()
    assert full["machine"]["process"] == "marking"
    assert full["kpis"]["pieces"] == 50
    assert full["kpis"]["cut_hours"] == 1.0
    assert len(full["daily_hours"]["2026-12-07"]) == 2

    admin = client.get("/api/report", params={"machine": "AM_02", "start": "2026-12-07", "end": "2026-12-07", "window": "admin"}).json()
    assert admin["kpis"]["pieces"] == 30


def test_proxy_mode_forwards_with_api_key(tmp_path, monkeypatch):
    monkeypatch.setenv("FACTORY_API_URL", "https://factory.example.com")
    monkeypatch.setenv("FACTORY_API_KEY", "secret-123")
    captured = {}

    class FakeResp:
        def __init__(self, body: bytes):
            self._buf = io.BytesIO(body)

        def read(self):
            return self._buf.read()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["key"] = req.get_header("X-api-key")
        return FakeResp(json.dumps({"machine": {"id": "EM_06"}, "kpis": {"pieces": 42}}).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = TestClient(create_app(tmp_path))

    res = client.get("/api/report", params={"machine": "EM_06", "window": "admin"})
    assert res.status_code == 200
    assert res.json()["kpis"]["pieces"] == 42
    assert captured["key"] == "secret-123"
    assert "window=admin" in captured["url"]


def test_proxy_mode_falls_back_when_factory_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("FACTORY_API_URL", "https://factory.example.com")
    monkeypatch.delenv("FACTORY_API_KEY", raising=False)

    def offline_urlopen(req, timeout=None):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", offline_urlopen)
    client = TestClient(create_app(tmp_path))

    health = client.get("/api/health").json()
    assert health["mode"] == "proxy"
    assert health["factory_online"] is False

    machines = client.get("/api/machines").json()
    assert machines["factory_offline"] is True

    report = client.get("/api/report", params={"machine": "EM_06"}).json()
    assert report["factory_offline"] is True
