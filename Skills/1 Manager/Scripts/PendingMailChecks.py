#!/usr/bin/env python3
"""List tracker jobs that need automated reconciliation across Inbox, Sent Mail, and LinkedIn Messaging."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language, language_code
from Lib.Paths import outreach_folder, project_root, tracker_path
from Lib.Status import Status
from Lib.Tracker import load_rows


def _contacts_for_job(root: Path, job_no: str, company: str) -> list[dict[str, Any]]:
    path = outreach_folder(root, job_no, company) / "contacts.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    selected = data.get("selected") or data.get("contacts") or []
    return [c for c in selected if isinstance(c, dict)]


def collect_pending_checks(root: Path) -> dict[str, list[dict[str, Any]]]:
    tpath = tracker_path(root)
    rows = load_rows(tpath) if tpath.is_file() else []
    result: dict[str, list[dict[str, Any]]] = {
        "apply_inbox": [],
        "apply_sent": [],
        "outreach_sent_email": [],
        "outreach_linkedin_check": [],
        "reply_inbox_email": [],
        "reply_linkedin_check": [],
    }

    for row in rows:
        raw_status = str(row.get("Status") or "").strip()
        if not raw_status:
            continue
        try:
            st = Status.parse(raw_status)
        except ValueError:
            continue

        job_no = str(row.get("Job No.") or "").strip()
        company = str(row.get("Company") or "").strip()
        title = str(row.get("Job Title") or "").strip()
        method = str(row.get("Application Method") or "").strip()
        base = {"job_no": job_no, "company": company, "job_title": title, "method": method}

        if st == Status.READY_TO_SUBMIT:
            result["apply_inbox"].append(base)
        elif st == Status.DRAFT_SAVED:
            result["apply_sent"].append(base)
        elif st == Status.OUTREACH_DRAFTED:
            contacts = _contacts_for_job(root, job_no, company)
            email_contacts = [c for c in contacts if str(c.get("channel") or "").lower() == "email"]
            li_contacts = [c for c in contacts if str(c.get("channel") or "").lower() == "linkedin"]
            if email_contacts:
                result["outreach_sent_email"].append({**base, "contacts": email_contacts})
            if li_contacts:
                result["outreach_linkedin_check"].append({**base, "contacts": li_contacts})
            if not email_contacts and not li_contacts:
                result["outreach_sent_email"].append({**base, "contacts": []})
        elif st == Status.CONTACTED:
            c_methods = {
                str(row.get("Contact 1 Method") or "").strip().lower(),
                str(row.get("Contact 2 Method") or "").strip().lower(),
            }
            if "email" in c_methods or not (c_methods - {""}):
                result["reply_inbox_email"].append(base)
            if "linkedin" in c_methods:
                result["reply_linkedin_check"].append(base)

    return result


def format_pending_checks_text(result: dict[str, list[dict[str, Any]]], language: str = "zh") -> str:
    lang = language_code(language)
    total = sum(len(v) for v in result.values())
    if total == 0:
        if lang == "zh":
            return "待确认记录核对完成，没有新的状态变更。下面开始扫描今日岗位邮件。"
        return "Reconciliation complete—no new status changes. Scanning today's job emails next."
    labels_zh = {
        "apply_inbox": "待查收投递确认邮件",
        "apply_sent": "待查已发送邮件投递",
        "outreach_sent_email": "待查已发送外联邮件",
        "outreach_linkedin_check": "待查 LinkedIn 外联状态",
        "reply_inbox_email": "待查外联邮件回复",
        "reply_linkedin_check": "待查 LinkedIn 外联回复",
    }
    labels_en = {
        "apply_inbox": "Pending application confirmation emails",
        "apply_sent": "Pending sent-mail application drafts",
        "outreach_sent_email": "Pending sent outreach emails",
        "outreach_linkedin_check": "Pending LinkedIn outreach checks",
        "reply_inbox_email": "Pending email outreach replies",
        "reply_linkedin_check": "Pending LinkedIn outreach replies",
    }
    labels = labels_zh if lang == "zh" else labels_en
    lines: list[str] = []
    for key, items in result.items():
        if not items:
            continue
        names = ", ".join(f"{item['job_no']} {item['company']}".strip() for item in items)
        lines.append(f"- {labels[key]} ({len(items)}): {names}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List pending mailbox and LinkedIn reconciliation checks")
    parser.add_argument("--root", default="")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    parser.add_argument("--language", default="")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    data = collect_pending_checks(root)
    if args.format == "text":
        lang = args.language.strip() or config_language(root)
        print(format_pending_checks_text(data, lang))
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
