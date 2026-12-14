#!/usr/bin/env python3
"""After the user says they sent the outreach, set Contacted and print the confirmation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.OutreachExt import (
    format_contacted_confirmation,
    job_label_parts,
    mark_contacted,
    normalize_channel,
    parse_contact_spec,
)
from Lib.Paths import outreach_folder, project_root, tracker_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mark outreach as sent and print the confirmation")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--date", default="", help="Contact date YYYY-MM-DD; default is today")
    parser.add_argument(
        "--contact",
        action="append",
        default=[],
        dest="contacts",
        help="name=...|title=...|channel=Email or LinkedIn|email=...|linkedin=...; repeatable",
    )
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    tracker = tracker_path(root)
    info = job_label_parts(tracker, args.job_no)
    job_no = info["job_no"]
    company = info["company"]
    contacts = []
    if args.contacts:
        try:
            contacts = [parse_contact_spec(item) for item in args.contacts]
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    else:
        lookup = outreach_folder(root, job_no, company) / "contacts.json"
        if lookup.is_file():
            payload = json.loads(lookup.read_text(encoding="utf-8"))
            contacts = list(payload.get("selected") or payload.get("contacts") or [])
    if not contacts:
        print("Provide --contact or a contacts.json with the people who were contacted.", file=sys.stderr)
        return 2
    for contact in contacts:
        contact["channel"] = normalize_channel(str(contact.get("channel") or contact.get("method") or ""))
    date = mark_contacted(tracker, job_no, contacts, contact_date=args.date or None)
    language = config_language(root, args.language or None)
    print(format_contacted_confirmation(job_no, company, contacts, date, language))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
