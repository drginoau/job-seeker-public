#!/usr/bin/env python3
"""Dedupe parsed jobs against the tracker and earlier radar logs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Paths import logs_dir, project_root, tracker_path
from Lib.Radar import dedupe, load_earlier_logs, parse_all, scan_directory
from Lib.Tracker import load_rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--tracker", default="")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    jobs = parse_all(scan_directory(Path(args.raw_dir)))
    tracker = Path(args.tracker) if args.tracker else tracker_path(root)
    rows = load_rows(tracker) if tracker.is_file() else []
    unique, duplicates = dedupe(jobs, rows, load_earlier_logs(logs_dir(root)))
    print(json.dumps({
        "unique": [job.as_dict() for job in unique],
        "duplicates": [job.as_dict() for job in duplicates],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
