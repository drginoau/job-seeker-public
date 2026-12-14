#!/usr/bin/env python3
"""Build Cover Letter PDF and application-email markdown from approved text."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Docs import build_cover_letter_pdf, default_output_paths, write_application_email
from Lib.Paths import job_folder, project_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--letter", required=True, help="Path to the approved English cover letter text")
    parser.add_argument("--company", required=True)
    parser.add_argument("--job-no", required=True)
    parser.add_argument("--root", default="")
    parser.add_argument("--name", default="", help="Candidate name, added if missing from the sign-off")
    parser.add_argument("--email-text", default="", help="Optional path to the approved application email")
    parser.add_argument("--outdir", default="", help="Override Data/Cover Letter/<No> <Short Company>/")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    folder = Path(args.outdir) if args.outdir else job_folder(root, args.job_no, args.company)
    folder.mkdir(parents=True, exist_ok=True)
    paths = default_output_paths(folder, args.company)
    text = Path(args.letter).read_text(encoding="utf-8")
    paths["letter_text"].write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    pdf = build_cover_letter_pdf(text, paths["pdf"], candidate_name=args.name)
    print(pdf)
    if args.email_text:
        email_path = write_application_email(Path(args.email_text).read_text(encoding="utf-8"), paths["email"])
        print(email_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
