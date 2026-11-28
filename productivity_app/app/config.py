from __future__ import annotations

import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.getenv("EM_DATA_ROOT", r"C:\Users\LEAN20\Documents\EM_Data"))
DB_PATH = Path(os.getenv("PRODUCTIVITY_DB", str(APP_DIR / "productivity.db")))
EXPORT_DIR = APP_DIR / "exports"

MACHINES = [
    {
        "machine": "EM_06",
        "cut_type": "vamp",
        "kind": "vamp",
        "oee_paths": ["EM_06/OEE/OEE.json"],
        "oee_globs": [],
        "worklog_dir": "EM_06/WorkLog",
        "app_log": "EM_06/log.txt",
        "oee_param": "EM_06/OEE/WG-20260302-不上传不良数/WG-20260302-不上传不良数/Config/Parameter.json",
    },
    {
        "machine": "EM_07",
        "cut_type": "vamp",
        "kind": "vamp",
        "oee_paths": [],
        "oee_globs": ["EM_07/WorkLog/20*/*.json"],
        "worklog_dir": "EM_07/WorkLog",
        "app_log": None,
        "aose_dir": "EM_07/WG-20260302-不上传不良数",
        "oee_param": "EM_07/WG-20260302-不上传不良数/Config/Parameter.json",
    },
    {
        "machine": "EM_08",
        "cut_type": "detail",
        "kind": "detail",
        "productivity_db": "EM_08/TroCutCAD/ProductivityData.db",
        "machine_db": "EM_08/TroCutCAD/AWCPrograms/MachineInfo.db",
        "syscfg": "EM_08/TroCutCAD/AWCCfg/SysCfg.ini",
        "gbos_dir": "EM_08/ITS3Data",
        "log_dir": "EM_08/TroCutCAD/AWCPrograms/LogInfo",
    },
    {
        "machine": "EM_04",
        "cut_type": "detail",
        "kind": "detail",
        "productivity_db": "EM_04/TroCutCAD/ProductivityData.db",
        "machine_db": "EM_04/TroCutCAD/AWCPrograms/MachineInfo.db",
        "syscfg": "EM_04/TroCutCAD/AWCCfg/SysCfg.ini",
        "gbos_dir": "EM_04/ITS3Data",
        "log_dir": "EM_04/TroCutCAD/AWCPrograms/LogInfo",
    },
]

ERROR_PATTERNS = (
    "failed",
    "error",
    "denied",
    "exception",
    "queryplanid",
    "updateoneiect",
    "saveoneplantodb",
)

SHIFT_DAY_START = "06:00:00"
SHIFT_NIGHT_START = "22:00:00"
