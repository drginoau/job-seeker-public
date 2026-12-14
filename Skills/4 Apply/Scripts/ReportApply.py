#!/usr/bin/env python3
"""Set Ready to Submit and print the pre-submit report. Do not write a screenshot file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Apply import (
    FormAnswerError,
    assert_english_answers,
    form_notes_path,
    format_pre_submit_report,
    load_job_row,
    mark_ready_to_submit,
    paper_form_text,
)
from Lib.Configutil import config_language
from Lib.Paths import job_folder, project_root, tracker_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report a form filled up to, but not including, Submit")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--lookup", default="", help="Path to Form Lookup.json; default is the job folder")
    parser.add_argument("--registered", action="store_true", help="A new account was registered for this form")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    tracker = tracker_path(root)
    row = load_job_row(tracker, args.job_no)
    company = str(row.get("Company") or "")
    job_no = str(row.get("Job No.") or args.job_no)
    lookup_file = Path(args.lookup) if args.lookup else job_folder(root, job_no, company) / "Form Lookup.json"
    payload = json.loads(lookup_file.read_text(encoding="utf-8")) if lookup_file.is_file() else {"answers": {}, "unknown": []}
    found = payload.get("answers") or {}
    unknown = list(payload.get("unknown") or [])
    try:
        assert_english_answers(found)
    except FormAnswerError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    notes = form_notes_path(root, job_no, company)
    text = paper_form_text(row, found, unknown)
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    method = str(row.get("Application Method") or "Platform")
    mark_ready_to_submit(tracker, job_no, method)
    language = config_language(root, args.language or None)
    print(
        format_pre_submit_report(
            job_no,
            company,
            found,
            unknown,
            language,
            registered=args.registered,
            method=method,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
