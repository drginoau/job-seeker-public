#!/usr/bin/env python3
"""Filter contacts and print the who-to-contact ask. Do not send anything."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.Outreach import should_skip_company
from Lib.OutreachExt import (
    format_contacts_found,
    format_outreach_disabled,
    format_skip_company,
    job_label_parts,
    load_outreach_context,
    outreach_attachments,
    outreach_is_enabled,
    parse_company_size,
    parse_contact_spec,
    rank_contacts,
    write_company_facts,
)
from Lib.Paths import outreach_folder, project_root, tracker_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Present outreach contacts and ask who to contact")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--company", default="")
    parser.add_argument("--business", default="", help="Short description of the company's work")
    parser.add_argument("--website", default="")
    parser.add_argument("--linkedin", default="")
    parser.add_argument("--address", default="")
    parser.add_argument("--size", default="", help="Company headcount, if known")
    parser.add_argument("--job-title", default="")
    parser.add_argument(
        "--contact",
        action="append",
        default=[],
        dest="contacts",
        help="name=...|title=...|email=...|linkedin=...|channel=...; repeatable",
    )
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    language = config_language(root, args.language or None)
    if not outreach_is_enabled(root):
        print(format_outreach_disabled(language))
        return 2
    tracker = tracker_path(root)
    info = job_label_parts(tracker, args.job_no)
    company = args.company or info["company"]
    job_no = info["job_no"]
    job_title = args.job_title or info["job_title"]
    skip, reason = should_skip_company(company, args.business)
    if skip:
        print(format_skip_company(job_no, company, reason, language))
        return 2
    try:
        candidates = [parse_contact_spec(item) for item in args.contacts]
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    size = parse_company_size(args.size)
    context = load_outreach_context(root, job_title)
    selected, backups = rank_contacts(
        candidates,
        company_size=size,
        job_title=job_title,
        discipline=str(context.get("discipline") or ""),
        cities=list(context.get("cities") or []),
        states=list(context.get("states") or []),
    )
    write_company_facts(
        tracker,
        job_no,
        website=args.website,
        linkedin=args.linkedin,
        address=args.address,
        business=args.business,
        company_size=size,
    )
    folder = outreach_folder(root, job_no, company)
    folder.mkdir(parents=True, exist_ok=True)
    payload = {
        "job_no": job_no,
        "company": company,
        "job_title": job_title,
        "website": args.website,
        "linkedin": args.linkedin,
        "address": args.address,
        "business": args.business,
        "company_size": size,
        "contacts": selected,
        "backups": backups,
        "attachments": [path.as_posix() for path in outreach_attachments(root, job_no=job_no, company=company)],
        "discipline": context.get("discipline") or "",
        "cities": context.get("cities") or [],
    }
    (folder / "contacts.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        format_contacts_found(
            job_no,
            company,
            selected,
            language,
            website=args.website,
            linkedin=args.linkedin,
            address=args.address,
            business=args.business,
            company_size=size,
            size_unknown=size is None,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
