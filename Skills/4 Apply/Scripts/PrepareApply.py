#!/usr/bin/env python3
"""Look up form answers, set Status=Filling, and print any questions still to ask."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Apply import DEFAULT_FORM_QUESTIONS, format_ask_unknowns, load_job_row, lookup_form, start_filling
from Lib.Configutil import config_language
from Lib.Paths import job_folder, project_root, tracker_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Look up form answers and ask only the unknown ones")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--question", action="append", default=[], dest="questions", help="Form question; repeatable")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    tracker = tracker_path(root)
    questions = args.questions or list(DEFAULT_FORM_QUESTIONS)
    start_filling(tracker, args.job_no)
    row = load_job_row(tracker, args.job_no)
    result = lookup_form(questions, root)
    company = str(row.get("Company") or "")
    job_no = str(row.get("Job No.") or args.job_no)
    folder = job_folder(root, job_no, company)
    folder.mkdir(parents=True, exist_ok=True)
    lookup_file = folder / "Form Lookup.json"
    lookup_file.write_text(json.dumps({"questions": questions, **result}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    language = config_language(root, args.language or None)
    print(
        format_ask_unknowns(
            job_no,
            company,
            list(result.get("unknown") or []),
            language,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
