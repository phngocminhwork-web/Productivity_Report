import os
import tempfile
from pathlib import Path

TEST_DIR = Path(tempfile.mkdtemp(prefix="em_productivity_test_"))
os.environ["PRODUCTIVITY_DB"] = str(TEST_DIR / "test_productivity.db")
os.environ["EM_DATA_ROOT"] = str(TEST_DIR / "data")

from app.db import init_db

init_db()
