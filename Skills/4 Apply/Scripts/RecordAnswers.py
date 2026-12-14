#!/usr/bin/env python3
"""Save the user's form answers to Data/Memory/QA.md and refresh the job lookup."""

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
    format_ask_unknowns,
    load_job_row,
    lookup_form,
    record_user_answers,
)
from Lib.Configutil import config_language
from Lib.Paths import job_folder, memory_path, project_root, tracker_path


def parse_pair(raw: str) -> tuple[str, str]:
    if "=" not in raw:
        raise ValueError(f"Each --answer must be written as question=answer, got {raw!r}")
    question, answer = raw.split("=", 1)
    question = question.strip()
    answer = answer.strip()
    if not question or not answer:
        raise ValueError(f"Each --answer must be written as question=answer, got {raw!r}")
    return question, answer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Save form answers to QA.md and refresh the lookup")
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument(
        "--answer",
        action="append",
        default=[],
        dest="answers",
        help="English form question=English answer; repeatable",
    )
    args = parser.parse_args(argv)
    if not args.answers:
        print("Provide at least one --answer 'question=answer'.", file=sys.stderr)
        return 2
    try:
        pairs = [parse_pair(item) for item in args.answers]
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    root = Path(args.root) if args.root else project_root(ROOT)
    tracker = tracker_path(root)
    row = load_job_row(tracker, args.job_no)
    company = str(row.get("Company") or "")
    job_no = str(row.get("Job No.") or args.job_no)
    language = config_language(root, args.language or None)
    try:
        record_user_answers(memory_path(root), pairs, job_no=job_no, english_form=True)
    except FormAnswerError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    folder = job_folder(root, job_no, company)
    lookup_file = folder / "Form Lookup.json"
    questions: list[str] = [question for question, _ in pairs]
    if lookup_file.is_file():
        payload = json.loads(lookup_file.read_text(encoding="utf-8"))
        questions = list(payload.get("questions") or questions)
    result = lookup_form(questions, root)
    folder.mkdir(parents=True, exist_ok=True)
    lookup_file.write_text(
        json.dumps({"questions": questions, **result}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    unknown = list(result.get("unknown") or [])
    if unknown:
        print(format_ask_unknowns(job_no, company, unknown, language))
    elif language == "en":
        print("Those answers are saved. I will keep filling the form and will not submit it.")
    else:
        print("答案已记下。我现在继续填，不会提交。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
