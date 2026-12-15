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


def test_proxy_mode_falls_back_on_http_403_and_uses_cooldown(tmp_path, monkeypatch):
    monkeypatch.setenv("FACTORY_API_URL", "https://factory.example.com")
    monkeypatch.setenv("FACTORY_OFFLINE_COOLDOWN", "60")
    monkeypatch.delenv("FACTORY_API_KEY", raising=False)
    calls = 0

    def forbidden_urlopen(req, timeout=None):
        nonlocal calls
        calls += 1
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", forbidden_urlopen)
    client = TestClient(create_app(tmp_path))

    first = client.get("/api/report", params={"machine": "EM_06"})
    second = client.get("/api/machines")
    third = client.get("/api/report", params={"machine": "EM_06"})
    assert first.status_code == 200
    assert first.json()["factory_offline"] is True
    assert second.status_code == 200
    assert second.json()["factory_offline"] is True
    assert third.status_code == 200
    assert calls == 1


def test_proxy_mode_serves_snapshot_with_filters_when_offline(tmp_path, monkeypatch):
    import gzip

    monkeypatch.setenv("FACTORY_API_URL", "https://factory.example.com")
    monkeypatch.delenv("FACTORY_API_KEY", raising=False)
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda req, timeout=None: (_ for _ in ()).throw(urllib.error.URLError("offline")),
    )

    snap_dir = tmp_path / "snapshots"
    snap_dir.mkdir()
    synced_at = "2026-12-09T14:55:00+07:00"
    (snap_dir / "machines.json").write_text(
        json.dumps({
            "items": [
                {"id": "ATOM_01", "name": "ATOM 01", "source": "ATOM_01", "status": "live", "group": "Cắt · ATOM", "process": "cutting"}
            ],
            "connected": 1,
            "synced_at": synced_at,
        }),
        encoding="utf-8",
    )
    atom_report = {
        "machine": {"id": "ATOM_01", "name": "ATOM 01", "source": "ATOM_01", "status": "live", "group": "Cắt · ATOM", "process": "cutting"},
        "period": {"start": "2026-12-09", "end": "2026-12-09", "first_day": "2026-12-09", "last_day": "2026-12-09", "calendar_days": 1, "active_days": 1, "missing_days": [], "window": "full"},
        "kpis": {"cycles": 5, "pieces": 50, "pairs": 25.0, "cut_hours": 2.0, "window_hours": 16.0, "idle_hours": 14.0, "cut_util_pct": 12.5, "pieces_per_cut_hour": 25.0, "pairs_per_cut_hour": 12.5, "pieces_per_active_day": 50.0, "pairs_per_active_day": 25.0, "distinct_models": 1},
        "daily": [{"date": "2026-12-09", "weekday": "T4", "first": "08:00:00", "last": "21:00:00", "cycles": 5, "pieces": 50, "pairs": 25.0, "cut_h": 2.0, "window_h": 16.0, "cut_util_pct": 12.5, "pcs_per_cut_h": 25.0, "pairs_per_cut_h": 12.5, "idle_over_5min_h": 1.0, "biggest_gap_min": 10.0}],
        "daily_hours": {"2026-12-09": [
            {"hour": 8, "cycles": 3, "pieces": 30, "pairs": 15.0, "cut_h": 1.0, "first": "08:00:00", "last": "08:30:00", "models": [{"model": "M1", "cycles": 3, "pieces": 30}]},
            {"hour": 20, "cycles": 2, "pieces": 20, "pairs": 10.0, "cut_h": 1.0, "first": "20:00:00", "last": "20:30:00", "models": [{"model": "M1", "cycles": 2, "pieces": 20}]},
        ]},
        "models": [{"model": "M1", "cycles": 5, "pieces": 50, "pairs": 25.0, "share_pct": 100.0, "cut_h": 2.0}],
        "weekly": [],
        "shifts": [],
        "shifts_3": [],
        "daily_shifts": {},
        "daily_shifts_3": {},
        "gaps_by_day": {},
        "top_gaps": [],
        "synced_at": synced_at,
    }
    with gzip.open(snap_dir / "ATOM_01.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(atom_report, fh)

    client = TestClient(create_app(tmp_path, snapshot_dir=snap_dir))

    health = client.get("/api/health").json()
    assert health["factory_online"] is False
    assert health["synced_at"] == synced_at

    machines = client.get("/api/machines").json()
    assert machines["connected"] == 1
    assert machines["factory_offline"] is True
    assert machines["items"][0]["id"] == "ATOM_01"

    full = client.get("/api/report", params={"machine": "ATOM_01"}).json()
    assert full["factory_offline"] is True
    assert full["synced_at"] == synced_at
    assert full["kpis"]["pieces"] == 50

    admin = client.get("/api/report", params={"machine": "ATOM_01", "window": "admin"}).json()
    assert admin["period"]["window"] == "admin"
    assert admin["kpis"]["pieces"] == 30
    assert admin["kpis"]["pairs"] == 15.0


def test_app_reads_raw_awc_em02_db_directly(tmp_path, monkeypatch):
    monkeypatch.delenv("FACTORY_API_URL", raising=False)
    monkeypatch.delenv("FACTORY_API_KEY", raising=False)
    db_path = tmp_path / "EM_02.db"
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE cuttime_info (id INTEGER PRIMARY KEY, passSeconds INTEGER, startTime TEXT, info_date TEXT, is_send TEXT)")
    con.execute("CREATE TABLE done_info (id INTEGER PRIMARY KEY, task_name TEXT, xingti_name TEXT, part_name TEXT, part_no TEXT, size TEXT, layer TEXT, done_cnt TEXT, done_usedseconds TEXT, done_cutedlength TEXT, done_badcnt TEXT, info_date TEXT, info_time TEXT, is_send TEXT)")
    con.execute("CREATE TABLE stop_info (id INTEGER PRIMARY KEY, nIndex INTEGER, passSeconds INTEGER, startTime TEXT, info_date TEXT, is_send TEXT)")
    con.execute("INSERT INTO done_info VALUES (1, 'T1', 'a', 'TPU', '10', '9', '1', '40', '3', '100', '0', '2026-12-10', '2026-12-10 08:15:00', '1')")
    con.execute("INSERT INTO stop_info VALUES (1, 10, 180, '2026-12-10 08:20:00', '2026-12-10', '1')")
    con.commit()
    con.close()

    client = TestClient(create_app(tmp_path))
    machines = {m["id"]: m for m in client.get("/api/machines").json()["items"]}
    assert machines["EM_02"]["status"] == "live"

    rep = client.get("/api/report", params={"machine": "EM_02"}).json()
    assert rep["kpis"]["pieces"] == 40


def test_proxy_mode_requests_gzip_caches_live_responses_and_sets_cache_headers(tmp_path, monkeypatch):
    import gzip

    monkeypatch.setenv("FACTORY_API_URL", "https://factory.example.com")
    monkeypatch.setenv("FACTORY_API_KEY", "secret-123")
    calls: list[tuple[str, str | None]] = []

    class FakeGzipResp:
        def __init__(self, body: bytes):
            self.headers = {"Content-Encoding": "gzip"}
            self._buf = io.BytesIO(gzip.compress(body))

        def read(self):
            return self._buf.read()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=None):
        calls.append((req.full_url, req.get_header("Accept-encoding")))
        if "/api/health" in req.full_url:
            return FakeGzipResp(json.dumps({"synced_at": "2026-12-15T10:00:00+07:00"}).encode("utf-8"))
        if "/api/machines" in req.full_url:
            return FakeGzipResp(json.dumps({"items": [], "connected": 0}).encode("utf-8"))
        return FakeGzipResp(json.dumps({"machine": {"id": "EM_06"}, "kpis": {"pieces": 99}}).encode("utf-8"))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = TestClient(create_app(tmp_path))

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers["cache-control"] == "no-store"

    m1 = client.get("/api/machines")
    m2 = client.get("/api/machines")
    assert m1.status_code == 200
    assert m2.status_code == 200
    assert "s-maxage=30" in m1.headers["cache-control"]

    r1 = client.get("/api/report", params={"machine": "EM_06", "source": "component"})
    r2 = client.get("/api/report", params={"machine": "EM_06", "source": "component"})
    assert r1.status_code == 200
    assert r2.json()["kpis"]["pieces"] == 99
    assert "s-maxage=30" in r1.headers["cache-control"]

    assert all(enc == "gzip" for _, enc in calls)
    assert sum(1 for url, _ in calls if "/api/machines" in url) == 1
    assert sum(1 for url, _ in calls if "/api/report" in url) == 1


def test_next_static_assets_serve_immutable_cache_control(tmp_path, monkeypatch):
    import productivity_web.app as web_app

    out_dir = tmp_path / "out"
    chunk_dir = out_dir / "_next" / "static" / "chunks"
    chunk_dir.mkdir(parents=True)
    (out_dir / "index.html").write_text("<html></html>", encoding="utf-8")
    (chunk_dir / "app.js").write_text("console.log(1);", encoding="utf-8")

    monkeypatch.setattr(web_app, "FRONTEND_OUT_DIR", out_dir)
    client = TestClient(create_app(tmp_path))

    root_res = client.get("/")
    assert root_res.headers["cache-control"] == "public, max-age=0, must-revalidate"

    asset_res = client.get("/_next/static/chunks/app.js")
    assert asset_res.status_code == 200
    assert asset_res.headers["cache-control"] == "public, max-age=31536000, immutable"
