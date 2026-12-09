from __future__ import annotations

import argparse
import gzip
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from productivity_web.app import DEFAULT_DATA_ROOT, SNAPSHOT_DIR, create_app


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
    for stale in output_dir.glob("*.json.gz"):
        if stale.name[:-8] not in live_ids:
            stale.unlink()

    exported: list[str] = []
    for machine_id in sorted(live_ids):
        resp = client.get("/api/report", params={"machine": machine_id})
        resp.raise_for_status()
        payload = resp.json()
        payload["synced_at"] = synced_at
        target = output_dir / f"{machine_id}.json.gz"
        with gzip.open(target, "wt", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
        exported.append(machine_id)

    csv_src = data_root / "bao_cao_ca.csv"
    if csv_dest is not None and csv_src.is_file() and csv_src.resolve() != csv_dest.resolve():
        shutil.copy2(csv_src, csv_dest)

    return {"synced_at": synced_at, "machines": exported, "output_dir": str(output_dir)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Export static snapshots from EM_DATA_ROOT.")
    parser.add_argument(
        "--data-root",
        type=Path,
        default=Path(os.environ.get("EM_DATA_ROOT", DEFAULT_DATA_ROOT)),
        help="Path to EM_DATA_ROOT containing WorkLog/.db files",
    )
    parser.add_argument("--output-dir", type=Path, default=SNAPSHOT_DIR)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    result = sync_snapshots(args.data_root.resolve(), output_dir=args.output_dir.resolve())
    if not args.quiet:
        print(f"Synced {len(result['machines'])} machines at {result['synced_at']}: {', '.join(result['machines'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
