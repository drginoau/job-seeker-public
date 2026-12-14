#!/usr/bin/env python3
"""Look up form answers from Profile/Applicant Profile.md and Data/Memory/QA.md."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Answers import append_qa, lookup_many
from Lib.Apply import FormAnswerError, assert_english_answer
from Lib.Paths import memory_path, profile_dir, project_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="")
    sub = parser.add_subparsers(dest="cmd", required=True)
    look = sub.add_parser("lookup")
    look.add_argument("questions", nargs="+", help="Form questions to look up")
    add = sub.add_parser("append")
    add.add_argument("--question", required=True)
    add.add_argument("--answer", required=True)
    add.add_argument("--job-no", default="")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    profile = profile_dir(root) / "Applicant Profile.md"
    qa = memory_path(root)
    if args.cmd == "lookup":
        print(json.dumps(lookup_many(args.questions, profile, qa), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "append":
        try:
            assert_english_answer(args.answer, args.question)
        except FormAnswerError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        append_qa(qa, args.question, args.answer, job_no=args.job_no)
        print(qa)
        return 0
    raise SystemExit(f"Unknown command {args.cmd}")


if __name__ == "__main__":
    raise SystemExit(main())
