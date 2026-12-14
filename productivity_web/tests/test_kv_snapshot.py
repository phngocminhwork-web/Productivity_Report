import gzip
import json
import urllib.error
import urllib.request

from fastapi.testclient import TestClient

import scripts.sync_static_snapshot as sync
from productivity_web.app import create_app
from scripts.sync_static_snapshot import upload_snapshots


class FakeResponse:
    def __init__(self, body: bytes = b"{}"):
        self.body = body

    def read(self) -> bytes:
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_kv_fallback_serves_machines_and_filtered_report(monkeypatch):
    monkeypatch.setenv("FACTORY_API_URL", "https://factory.example.com")
    monkeypatch.setenv("FACTORY_API_KEY", "secret")
    machines = {"items": [{"id": "EM_06"}], "connected": 1, "synced_at": "2026-12-11T09:00:00+07:00"}
    report = {
        "machine": {"id": "EM_06"},
        "kpis": {"pieces": 10},
        "daily": [{"date": "2026-12-10", "pieces": 10, "cycles": 10, "pairs": 0, "cut_h": 2, "window_h": 9}],
        "daily_hours": {
            "2026-12-10": [
                {"hour": 7, "pieces": 4, "cycles": 4, "pairs": 0, "cut_h": 1, "first": "07:00:00", "last": "07:59:59"},
                {"hour": 20, "pieces": 6, "cycles": 6, "pairs": 0, "cut_h": 1, "first": "20:00:00", "last": "20:59:59"},
            ]
        },
        "synced_at": "2026-12-11T09:00:00+07:00",
    }
    kv = {
        "https://factory.example.com/snapshot/machines.json": json.dumps(machines).encode(),
        "https://factory.example.com/snapshot/EM_06.json.gz": gzip.compress(json.dumps(report).encode()),
    }

    def fake_urlopen(req, timeout=None):
        if req.full_url in kv:
            return FakeResponse(kv[req.full_url])
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = TestClient(create_app())

    health = client.get("/api/health").json()
    assert health["factory_online"] is False
    assert health["snapshot_source"] == "kv"
    assert health["synced_at"] == machines["synced_at"]

    machines_payload = client.get("/api/machines").json()
    assert machines_payload["connected"] == 1
    assert machines_payload["factory_offline"] is True

    payload = client.get("/api/report", params={"machine": "EM_06", "window": "admin"}).json()
    assert payload["factory_offline"] is True
    assert payload["snapshot_source"] == "kv"
    assert payload["daily"][0]["pieces"] == 4


def test_upload_skips_unchanged_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(sync, "REPO_ROOT", tmp_path)
    (tmp_path / "machines.json").write_text(json.dumps({"items": [], "synced_at": "a"}), encoding="utf-8")
    with gzip.open(tmp_path / "EM_06.json.gz", "wt", encoding="utf-8") as fh:
        json.dump({"daily": [{"date": "2026-12-10"}], "synced_at": "a"}, fh)

    puts = []

    def fake_urlopen(req, timeout=None):
        assert req.get_method() == "PUT"
        puts.append(req.full_url)
        return FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    assert upload_snapshots(tmp_path, "https://factory.example.com/snapshot", "secret") == 2
    (tmp_path / "machines.json").write_text(json.dumps({"items": [], "synced_at": "b"}), encoding="utf-8")
    assert upload_snapshots(tmp_path, "https://factory.example.com/snapshot", "secret") == 0
    assert len(puts) == 2


def test_kv_404_does_not_trigger_offline_cooldown(monkeypatch, tmp_path):
    monkeypatch.setenv("FACTORY_API_URL", "https://factory.example.com")
    monkeypatch.setenv("FACTORY_API_KEY", "secret")
    report = {
        "machine": {"id": "EM_06"},
        "kpis": {"pieces": 4},
        "daily": [{"date": "2026-12-10", "pieces": 4, "cycles": 4, "pairs": 0, "cut_h": 1, "window_h": 24}],
        "daily_hours": {"2026-12-10": [{"hour": 8, "pieces": 4, "cycles": 4, "pairs": 0, "cut_h": 1, "first": "08:00:00", "last": "08:59:59"}]},
        "synced_at": "2026-12-11T09:00:00+07:00",
    }
    kv = {"https://factory.example.com/snapshot/EM_06.json.gz": gzip.compress(json.dumps(report).encode())}

    def fake_urlopen(req, timeout=None):
        if req.full_url in kv:
            return FakeResponse(kv[req.full_url])
        if req.full_url.endswith("/snapshot/EM_01.json.gz"):
            raise urllib.error.HTTPError(req.full_url, 404, "Not found", {}, None)
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = TestClient(create_app(snapshot_dir=tmp_path))

    missing = client.get("/api/report", params={"machine": "EM_01"}).json()
    assert missing["kpis"]["pieces"] == 0

    found = client.get("/api/report", params={"machine": "EM_06"}).json()
    assert found["snapshot_source"] == "kv"
    assert found["kpis"]["pieces"] == 4


def test_sync_main_upload_requires_http_url(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("FACTORY_API_URL", raising=False)
    monkeypatch.setenv("FACTORY_API_KEY", "secret")
    monkeypatch.setattr(sync, "sync_snapshots", lambda data_root, output_dir: {"machines": [], "synced_at": "t"})
    monkeypatch.setattr("sys.argv", ["sync_static_snapshot.py", "--data-root", str(tmp_path), "--output-dir", str(tmp_path), "--upload"])
    assert sync.main() == 1
    assert "Missing FACTORY_API_URL or FACTORY_API_KEY" in capsys.readouterr().err
