import gzip
import json
import urllib.error
import urllib.request

from fastapi.testclient import TestClient

from productivity_web.app import create_app
from productivity_web.tests.test_proxy_and_factory import _create_sample_db
from scripts.sync_static_snapshot import sync_snapshots


def test_sync_snapshots_exports_live_machines_and_csv(tmp_path, monkeypatch):
    data_root = tmp_path / "server_data"
    data_root.mkdir()
    _create_sample_db(data_root / "EM_06.db")
    (data_root / "bao_cao_ca.csv").write_text("may,ngay,ca\nEM_06,2026-12-01,Ca 1\n", encoding="utf-8-sig")

    snap_dir = tmp_path / "snapshots"
    snap_dir.mkdir()
    with gzip.open(snap_dir / "OLD_99.json.gz", "wt", encoding="utf-8") as fh:
        json.dump({"stale": True}, fh)

    csv_dest = tmp_path / "bao_cao_ca.csv"
    result = sync_snapshots(data_root, output_dir=snap_dir, csv_dest=csv_dest)

    assert "EM_06" in result["machines"]
    assert not (snap_dir / "OLD_99.json.gz").exists()
    assert (snap_dir / "machines.json").is_file()
    assert (snap_dir / "EM_06.json.gz").is_file()
    assert csv_dest.is_file()

    monkeypatch.setenv("FACTORY_API_URL", "https://factory.example.com")
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda req, timeout=None: (_ for _ in ()).throw(urllib.error.URLError("offline")),
    )
    client = TestClient(create_app(tmp_path / "empty_root", snapshot_dir=snap_dir))
    payload = client.get("/api/report", params={"machine": "EM_06"}).json()
    assert payload["factory_offline"] is True
    assert payload["kpis"]["pieces"] == 10
    assert payload["synced_at"] == result["synced_at"]
