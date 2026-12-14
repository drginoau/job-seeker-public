#!/usr/bin/env python3
"""Run the radar pipeline on a saved raw-email folder and write a log plus a discuss file."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import load_config
from Lib.Paths import jobs_dir, logs_dir, profile_dir, project_root, tracker_path
from Lib.Radar import language_code, run_radar, write_log


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True, help="Data/Jobs/Raw/<date>/ with .eml/.html/.txt")
    parser.add_argument("--root", default="")
    parser.add_argument("--day", default="", help="Log date stamp, default: the raw folder name")
    parser.add_argument("--language", default="", help="zh or en; default: Config.yaml language")
    parser.add_argument("--window-start", default="", help="Scan window start ISO")
    parser.add_argument("--window-end", default="", help="Scan window end ISO")
    parser.add_argument(
        "--roles",
        action="append",
        default=[],
        help="Optional target role override (repeatable or comma-separated) for ad-hoc queries",
    )
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    raw = Path(args.raw_dir)
    day = args.day or raw.name
    config = load_config(root)
    language = language_code(args.language or config.get("language") or "zh")
    if args.roles:
        roles = [
            part.strip()
            for item in args.roles
            for part in str(item).split(",")
            if part.strip()
        ]
    else:
        roles = list(config.get("target_roles") or [])
    discuss = jobs_dir(root) / f"Discuss {day}.json"
    payload = run_radar(
        raw_dir=raw,
        tracker_path=tracker_path(root),
        filters_path=profile_dir(root) / "Job Filters.md",
        logs_dir=logs_dir(root),
        language=language,
        target_roles=roles,
        discuss_file=discuss,
        day=day,
        window_start=args.window_start,
        window_end=args.window_end,
    )
    log_path = write_log(payload, logs_dir(root), day)
    print(log_path)
    print(payload["discuss_file"])
    print(payload["summary"])
    print()
    print(payload["review_list"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
