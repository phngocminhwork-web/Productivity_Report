from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from productivity_web.app import DEFAULT_DATA_ROOT, SNAPSHOT_DIR, create_app

# EM_06/EM_07 cắt cả vamp (cycles) và chi tiết (*_Component.db).
COMPONENT_MACHINES = ("EM_06", "EM_07")


def sync_snapshots(
    data_root: Path,
    output_dir: Path = SNAPSHOT_DIR,
    csv_dest: Path | None = REPO_ROOT / "bao_cao_ca.csv",
) -> dict:
    """Export live machine reports from data_root into compressed static snapshots."""
    prev_url = os.environ.pop("FACTORY_API_URL", None)
    prev_key = os.environ.pop("FACTORY_API_KEY", None)
    try:
        app = create_app(data_root=data_root, snapshot_dir=output_dir)
    finally:
        if prev_url is not None:
            os.environ["FACTORY_API_URL"] = prev_url
        if prev_key is not None:
            os.environ["FACTORY_API_KEY"] = prev_key

    output_dir.mkdir(parents=True, exist_ok=True)
    synced_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    client = TestClient(app)

    machines_payload = client.get("/api/machines").json()
    machines_payload["synced_at"] = synced_at
    (output_dir / "machines.json").write_text(
        json.dumps(machines_payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    live_ids = {item["id"] for item in machines_payload.get("items", []) if item.get("status") == "live"}
    component_ids = {f"{m}_Component" for m in COMPONENT_MACHINES if m in live_ids}
    for stale in output_dir.glob("*.json.gz"):
        if stale.name[:-8] not in live_ids | component_ids:
            stale.unlink()

    exported: list[str] = []
    for machine_id in sorted(live_ids):
        # EM_06/EM_07 mặc định trả bản chi tiết; bản `<máy>.json.gz` phải là vamp.
        params = {"machine": machine_id, "source": "vamp"} if machine_id in COMPONENT_MACHINES else {"machine": machine_id}
        resp = client.get("/api/report", params=params)
        resp.raise_for_status()
        payload = resp.json()
        payload["synced_at"] = synced_at
        target = output_dir / f"{machine_id}.json.gz"
        with gzip.open(target, "wt", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
        exported.append(machine_id)

    for machine_id in sorted(component_ids):
        resp = client.get("/api/report", params={"machine": machine_id[:-10], "source": "component"})
        if resp.status_code != 200:
            continue
        payload = resp.json()
        payload["synced_at"] = synced_at
        with gzip.open(output_dir / f"{machine_id}.json.gz", "wt", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
        exported.append(machine_id)

    csv_src = data_root / "bao_cao_ca.csv"
    if csv_dest is not None and csv_src.is_file() and csv_src.resolve() != csv_dest.resolve():
        shutil.copy2(csv_src, csv_dest)

    return {"synced_at": synced_at, "machines": exported, "output_dir": str(output_dir)}


def _payload_hash(path: Path) -> str:
    raw = path.read_bytes()
    if path.suffix == ".gz" or path.name == "machines.json":
        payload = json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
        payload.pop("synced_at", None)
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def upload_snapshots(output_dir: Path, upload_url: str, api_key: str) -> int:
    manifest_path = output_dir / ".upload_manifest.json"
    previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    content_types = {
        "machines.json": "application/json",
        "bao_cao_ca.csv": "text/csv; charset=utf-8",
    }
    keys = sorted({p.name for p in output_dir.glob("*.json.gz")} | {"machines.json", "bao_cao_ca.csv"})
    manifest: dict[str, str] = {}
    uploaded = 0
    for key in keys:
        path = output_dir / key
        if not path.is_file():
            path = REPO_ROOT / key
        if not path.is_file():
            continue
        digest = _payload_hash(path)
        manifest[key] = digest
        if previous.get(key) == digest:
            continue
        content_type = content_types.get(key, "application/gzip" if key.endswith(".json.gz") else "application/octet-stream")
        req = urllib.request.Request(
            f"{upload_url.rstrip('/')}/{key}",
            data=path.read_bytes(),
            method="PUT",
            headers={"X-API-Key": api_key, "Content-Type": content_type, "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
        uploaded += 1
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return uploaded


def main() -> int:
    parser = argparse.ArgumentParser(description="Export static snapshots from EM_DATA_ROOT.")
    parser.add_argument(
        "--data-root",
        type=Path,
        default=Path(os.environ.get("EM_DATA_ROOT", DEFAULT_DATA_ROOT)),
        help="Path to EM_DATA_ROOT containing WorkLog/.db files",
    )
    parser.add_argument("--output-dir", type=Path, default=SNAPSHOT_DIR)
    parser.add_argument("--upload", action="store_true", help="Push snapshots to the Worker KV")
    parser.add_argument("--upload-url", default=f"{os.environ.get('FACTORY_API_URL', '').rstrip('/')}/snapshot")
    parser.add_argument("--api-key", default=os.environ.get("FACTORY_API_KEY", ""))
    args = parser.parse_args()

    result = sync_snapshots(args.data_root.resolve(), output_dir=args.output_dir.resolve())
    print(f"Synced {len(result['machines'])} machines at {result['synced_at']}: {', '.join(result['machines'])}")
    if args.upload:
        if not args.api_key or not args.upload_url.startswith(("http://", "https://")):
            print("Missing FACTORY_API_URL or FACTORY_API_KEY", file=sys.stderr)
            return 1
        try:
            count = upload_snapshots(args.output_dir.resolve(), args.upload_url, args.api_key)
        except (urllib.error.URLError, OSError) as exc:
            print(f"Upload failed: {exc}", file=sys.stderr)
            return 1
        print(f"Uploaded {count} keys")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
