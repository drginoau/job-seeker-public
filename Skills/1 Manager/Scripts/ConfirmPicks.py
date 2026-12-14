#!/usr/bin/env python3
"""After jobs are added and marked Picked, print the confirmation and queue the rest."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.Paths import pending_path, project_root, tracker_path as default_tracker
from Lib.Pick import confirm_picks


def _values(raw: list[str]) -> list[str]:
    items: list[str] = []
    for part in raw:
        for piece in str(part).replace("，", ",").split(","):
            piece = piece.strip()
            if piece:
                items.append(piece)
    return items


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Confirm picked jobs from the tracker")
    parser.add_argument("--root", default="")
    parser.add_argument("--tracker", default="")
    parser.add_argument("--pending", default="")
    parser.add_argument("--jobs", nargs="+", required=True, help="Job Nos. in pick order, e.g. 002 003 004")
    parser.add_argument("--indexes", nargs="*", default=[], help="Numbers the user typed, e.g. 1 2 3")
    parser.add_argument("--language", default="", help="zh or en; default from Config.yaml")
    parser.add_argument("--writing", default="", help="Job No. to start writing; default is the first --jobs value")
    parser.add_argument("--no-drafting", action="store_true", help="Do not set the first job to Drafting")
    parser.add_argument("--no-queue", action="store_true", help="Do not write waiting jobs to Pending.md")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    tracker = Path(args.tracker) if args.tracker else default_tracker(root)
    pending = None if args.no_queue else (Path(args.pending) if args.pending else pending_path(root))
    language = config_language(root, args.language or None)
    text = confirm_picks(
        tracker,
        _values(args.jobs),
        pending_path=pending,
        language=language,
        indexes=_values(args.indexes) or None,
        writing_job_no=args.writing or None,
        start_writing=not args.no_drafting,
    )
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
