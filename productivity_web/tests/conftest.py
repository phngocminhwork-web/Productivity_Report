from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from productivity_web.app import create_app


@pytest.fixture()
def client(tmp_path: Path):
    with TestClient(create_app(tmp_path)) as test_client:
        yield test_client


@pytest.fixture()
def worklog(tmp_path: Path) -> Path:
    folder = tmp_path / "20261127_EM06" / "WorkLog" / "2026-11"
    folder.mkdir(parents=True)
    record = (
        b"Detail\t" + b'{"data":[["R",5]]}'
        + b"\tFeedLength\t334\tFileName\tMODEL A"
        + b"\tRecordTime\t07:15:00\tWorkCount\t5"
        + b"\tWorkMode\t1\tWorkTime\t60\t\t\r\n"
    )
    (folder / "2026-11-2.dat").write_bytes(record * 2)
    rollover = (
        b"Detail\t" + b'{"data":[["R",4]]}'
        + b"\tFeedLength\t334\tFileName\tMODEL B"
        + b"\tRecordTime\t00:20:00\tWorkCount\t4"
        + b"\tWorkMode\t1\tWorkTime\t60\t\t\r\n"
    )
    (folder / "2026-11-3.dat").write_bytes(rollover)
    return tmp_path
