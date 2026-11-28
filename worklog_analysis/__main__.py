from __future__ import annotations

import argparse
import json
from pathlib import Path

from .report import generate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="worklog_analysis",
        description="Analyze a GBOS cutting-machine WorkLog and emit a productivity report.",
    )
    parser.add_argument("worklog", type=Path, help="WorkLog directory containing YYYY-M-D.dat / .opr files")
    parser.add_argument("-o", "--outdir", type=Path, default=None, help="Output directory (default: <worklog>/../reports)")
    parser.add_argument("--machine", default="EM_06", help="Machine label used in the report")
    parser.add_argument("--start-date", default=None, help="First day to include (YYYY-MM-DD; overrides machine default)")
    parser.add_argument("--end-date", default=None, help="Last day to include (YYYY-MM-DD; overrides machine default)")
    args = parser.parse_args(argv)

    worklog = args.worklog.resolve()
    if not worklog.is_dir():
        parser.error(f"not a directory: {worklog}")
    outdir = (args.outdir or worklog.parent / "reports").resolve()

    paths = generate(worklog, outdir, args.machine, args.start_date, args.end_date)
    summary = json.loads(paths["json"].read_text(encoding="utf-8"))
    print(f"machine            : {args.machine}")
    print(f"filter             : {summary.get('start_date') or 'all'} -> {summary.get('end_date') or 'latest'}")
    print(f"period             : {summary['first_day']} -> {summary['last_day']} ({summary['active_days']}/{summary['calendar_days']} active days)")
    print(f"cycles / pieces    : {summary['cycles']:,} / {summary['pieces']:,.0f}")
    print(f"cut hours / window : {summary['cut_hours']:,.1f} h / {summary['window_hours']:,.1f} h")
    print(f"cut utilization    : {summary['cut_utilization'] * 100:.1f}%")
    print(f"pieces per cut-hour: {summary['pieces_per_cut_hour']:.0f}")
    print(f"unnamed model      : {summary['unnamed_pct']:.1f}% of pieces")
    for key in ("html", "excel", "json", "daily", "cycles", "models", "stops"):
        print(f"{key:19s}: {paths[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
