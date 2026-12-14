#!/usr/bin/env python3
"""After the user says they submitted: set Status=Applied and print the confirmation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Apply import format_applied_confirmation, load_job_row, mark_applied
from Lib.Configutil import config_language
from Lib.Paths import project_root, tracker_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mark a job Applied after the user submitted it")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--date", default="", help="Applied Date YYYY-MM-DD; default is today")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    tracker = tracker_path(root)
    row = load_job_row(tracker, args.job_no)
    applied_date = mark_applied(tracker, args.job_no, applied_date=args.date or None)
    language = config_language(root, args.language or None)
    print(
        format_applied_confirmation(
            str(row.get("Job No.") or args.job_no),
            str(row.get("Company") or ""),
            applied_date,
            language,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
