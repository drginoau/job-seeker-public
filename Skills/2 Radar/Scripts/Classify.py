#!/usr/bin/env python3
"""Classify unique jobs from a parse/dedupe JSON file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Filters import parse_job_filters
from Lib.Paths import profile_dir, project_root, tracker_path
from Lib.Radar import JobAd, classify_jobs, format_review_list
from Lib.Tracker import load_rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", required=True, help="JSON list of jobs, or {unique: [...]}")
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--roles", nargs="*", default=[])
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    raw = json.loads(Path(args.jobs).read_text(encoding="utf-8"))
    items = raw.get("unique", raw) if isinstance(raw, dict) else raw
    jobs = [JobAd(**{k: v for k, v in item.items() if k in JobAd.__dataclass_fields__}) for item in items]
    rules = parse_job_filters(profile_dir(root) / "Job Filters.md")
    rows = load_rows(tracker_path(root)) if tracker_path(root).is_file() else []
    classified = classify_jobs(jobs, rows, rules, target_roles=args.roles)
    print(json.dumps([job.as_dict() for job in classified], ensure_ascii=False, indent=2))
    print(format_review_list(classified, args.language), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
