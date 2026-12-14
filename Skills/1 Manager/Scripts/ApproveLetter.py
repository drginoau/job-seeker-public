#!/usr/bin/env python3
"""After the user says 定稿: set Status=Approved and print the next-step options."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Approve import approve_letter
from Lib.Configutil import config_language
from Lib.Paths import pending_path, project_root, tracker_path as default_tracker


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mark a Cover Letter as 定稿 and print the next step")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--tracker", default="")
    parser.add_argument("--pending", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--no-queue", action="store_true", help="Do not refresh Data/Pending.md")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    tracker = Path(args.tracker) if args.tracker else default_tracker(root)
    pending = None if args.no_queue else (Path(args.pending) if args.pending else pending_path(root))
    language = config_language(root, args.language or None)
    print(approve_letter(tracker, args.job_no, language=language, pending_path=pending))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
