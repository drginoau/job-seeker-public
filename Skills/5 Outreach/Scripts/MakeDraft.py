#!/usr/bin/env python3
"""Fill the user's outreach draft for one or more contacts, and print the next action. Do not ask the user to confirm the draft."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.Outreach import is_hr_or_recruiter, make_draft, should_skip_company
from Lib.OutreachExt import (
    first_name,
    outreach_attachments,
    format_outreach_actions,
    format_skip_company,
    job_label_parts,
    linkedin_inmail_mode,
    mark_outreach_drafted,
    normalize_channel,
    outreach_filename,
    parse_contact_spec,
    prepare_outreach_message,
    suggested_channel,
)
from Lib.Paths import outreach_folder, profile_dir, project_root, tracker_path


def _values(contact: dict[str, str], company: str, job_title: str, your_name: str, your_field: str, extra: dict[str, str]) -> dict[str, str]:
    full = contact.get("name") or ""
    values = {
        "name": first_name(full) or full,
        "first name": first_name(full) or full,
        "full name": full,
        "title": contact.get("title") or "",
        "their role": contact.get("title") or "",
        "company": company,
        "job": job_title,
        "job title": job_title,
        "your name": your_name,
        "your field": your_field,
    }
    values.update(extra)
    return values


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--company", default="")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--name", default="", help="Contact name (single contact)")
    parser.add_argument("--title", default="", help="Contact title")
    parser.add_argument("--job-title", default="")
    parser.add_argument("--your-name", default="")
    parser.add_argument("--your-field", default="")
    parser.add_argument("--channel", default="")
    parser.add_argument("--email", default="")
    parser.add_argument("--linkedin", default="")
    parser.add_argument("--business", default="", help="Company description, used in skip checks")
    parser.add_argument("--template", default="")
    parser.add_argument("--output", default="", help="Only used when drafting a single contact")
    parser.add_argument(
        "--contact",
        action="append",
        default=[],
        dest="contacts",
        help="name=...|title=...|channel=...|email=...|linkedin=...; repeatable",
    )
    parser.add_argument("fields", nargs="*", help="Extra Placeholder=value pairs")
    args = parser.parse_args(argv)

    root = Path(args.root) if args.root else project_root(ROOT)
    language = config_language(root, args.language or None)
    tracker = tracker_path(root)
    info = job_label_parts(tracker, args.job_no)
    company = args.company or info["company"]
    job_no = info["job_no"]
    job_title = args.job_title or info["job_title"]

    skip, reason = should_skip_company(company, args.business)
    if skip:
        print(format_skip_company(job_no, company, reason, language))
        return 2

    contacts: list[dict[str, str]] = []
    if args.contacts:
        try:
            contacts = [parse_contact_spec(item) for item in args.contacts]
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    elif args.name:
        contacts = [
            {
                "name": args.name,
                "title": args.title,
                "channel": args.channel,
                "email": args.email,
                "linkedin": args.linkedin,
            }
        ]
    else:
        lookup = outreach_folder(root, job_no, company) / "contacts.json"
        if lookup.is_file():
            payload = json.loads(lookup.read_text(encoding="utf-8"))
            contacts = list(payload.get("selected") or payload.get("contacts") or [])

    if not contacts:
        print("Provide --contact, --name, or a contacts.json.", file=sys.stderr)
        return 2

    for contact in contacts:
        if is_hr_or_recruiter(str(contact.get("title") or ""), str(contact.get("name") or "")):
            print(
                json.dumps({"skip": True, "reason": "HR or recruiter", "name": contact.get("name")}, ensure_ascii=False)
            )
            return 2
        contact["channel"] = normalize_channel(str(contact.get("channel") or "")) or suggested_channel(contact)

    extra: dict[str, str] = {}
    for item in args.fields:
        if "=" not in item:
            raise SystemExit(f"Expected key=value, got {item!r}")
        key, _, value = item.partition("=")
        extra[key] = value

    template = Path(args.template) if args.template else profile_dir(root) / "Outreach Draft.md"
    folder = outreach_folder(root, job_no, company)
    drafts = []
    written = []
    for contact in contacts:
        if args.output and len(contacts) == 1:
            output = Path(args.output)
        else:
            output = folder / outreach_filename(company, str(contact.get("name") or ""))
        path = make_draft(
            template,
            output,
            _values(contact, company, job_title, args.your_name, args.your_field, extra),
        )
        text = prepare_outreach_message(
            path.read_text(encoding="utf-8"),
            str(contact.get("channel") or ""),
            str(contact.get("name") or ""),
        )
        path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
        item = dict(contact)
        item["path"] = str(path)
        item["text"] = text
        drafts.append(item)
        written.append(item)

    mark_outreach_drafted(tracker, job_no)
    folder.mkdir(parents=True, exist_ok=True)
    lookup = folder / "contacts.json"
    payload = {}
    if lookup.is_file():
        payload = json.loads(lookup.read_text(encoding="utf-8"))
    payload.update({"job_no": job_no, "company": company, "job_title": job_title, "selected": written, "attachments": [path.as_posix() for path in outreach_attachments(root, job_no=job_no, company=company)]})
    lookup.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        format_outreach_actions(
            job_no,
            company,
            drafts,
            language,
            inmail_mode=linkedin_inmail_mode(root),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
