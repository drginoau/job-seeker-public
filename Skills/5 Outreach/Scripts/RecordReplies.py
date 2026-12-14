#!/usr/bin/env python3
"""Record outreach replies or a connection acceptance and print what to tell the user. Do not send."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.OutreachExt import (
    format_replies_found,
    job_label_parts,
    mark_replies,
    parse_contact_spec,
)
from Lib.Paths import project_root, tracker_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record outreach replies and print the user-facing notice")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--date", default="", help="Reply date YYYY-MM-DD; default is today")
    parser.add_argument(
        "--reply",
        action="append",
        default=[],
        dest="replies",
        help="name=...|channel=Email or LinkedIn|text=... or kind=accepted; repeatable",
    )
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    tracker = tracker_path(root)
    info = job_label_parts(tracker, args.job_no)
    job_no = info["job_no"]
    company = info["company"]
    events: list[dict[str, str]] = []
    try:
        events = [parse_contact_spec(item) for item in args.replies]
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    date = mark_replies(tracker, job_no, events, reply_date=args.date or None)
    language = config_language(root, args.language or None)
    text = format_replies_found(job_no, company, events, language, reply_date=date)
    if text:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
