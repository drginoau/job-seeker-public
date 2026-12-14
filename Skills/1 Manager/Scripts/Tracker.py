#!/usr/bin/env python3
"""CLI for Data/Tracker.xlsx. All logic lives in Lib/Tracker.py."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.Paths import project_root, tracker_path as default_tracker
from Lib.Status import STATUSES
from Lib.Tracker import (
    add_row,
    apply_colors,
    autofit_columns,
    backup,
    ensure_schema,
    init_tracker,
    load_rows,
    set_single_line_heights,
    set_status,
    skip_job,
)


def _tracker(args: argparse.Namespace) -> Path:
    if args.tracker:
        return Path(args.tracker)
    root = Path(args.root) if args.root else project_root(ROOT)
    return default_tracker(root)


def _fields(pairs: list[str]) -> dict:
    data: dict = {}
    for item in pairs:
        if "=" not in item:
            raise SystemExit(f"Expected key=value, got {item!r}")
        key, _, value = item.partition("=")
        data[key] = value
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Maintain Data/Tracker.xlsx")
    parser.add_argument("--root", default="", help="Product root (optional)")
    parser.add_argument("--tracker", default="", help="Path to Tracker.xlsx")
    sub = parser.add_subparsers(dest="cmd", required=True)

    init_p = sub.add_parser("init", help="Create a fresh 35-col Tracker.xlsx (zh or en)")
    init_p.add_argument("--language", default="", help="zh or en")
    sub.add_parser("schema", help="Migrate older Tracker.xlsx and restyle")
    sub.add_parser("backup", help="Copy the tracker into Data/Backups/")
    sub.add_parser("list", help="Print rows as JSON")
    add = sub.add_parser("add", help="Append a job and return its Job No.")
    add.add_argument("fields", nargs="*", help="Header=value pairs, e.g. Company=Acme")
    sett = sub.add_parser("set", help="Update a job by Job No.")
    sett.add_argument("--job-no", required=True)
    sett.add_argument("fields", nargs="*", help="Header=value pairs, including Status=...")
    skip_p = sub.add_parser("skip", help="Remove an unapplied job (releasing Job No.) and record as skipped")
    skip_p.add_argument("--job-no", required=True)
    skip_p.add_argument("--reason", default="")
    sub.add_parser("colors", help="Re-apply Yes/No colours")
    sub.add_parser("autofit", help="Auto-fit column widths (CJK width = 2)")
    heights = sub.add_parser("heights", help="Set single-line row heights")
    heights.add_argument("--height", type=float, default=22.0)
    sub.add_parser("statuses", help="Print the status enum")

    args = parser.parse_args(argv)
    path = _tracker(args) if args.cmd != "statuses" else Path()

    if args.cmd == "statuses":
        print("\n".join(STATUSES))
        return 0
    if args.cmd == "init":
        root = Path(args.root) if args.root else project_root(ROOT)
        lang = args.language.strip() or config_language(root)
        out = init_tracker(path, language=lang)
        print(out)
        return 0
    if args.cmd == "schema":
        changed = ensure_schema(path)
        print("updated" if changed else "unchanged")
        return 0
    if args.cmd == "backup":
        print(backup(path))
        return 0
    if args.cmd == "list":
        print(json.dumps(load_rows(path), default=str, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "add":
        job_no = add_row(path, _fields(args.fields))
        print(job_no)
        return 0
    if args.cmd == "set":
        set_status(path, args.job_no, _fields(args.fields))
        print(args.job_no)
        return 0
    if args.cmd == "skip":
        res = skip_job(path, args.job_no, reason=args.reason)
        print(json.dumps(res, ensure_ascii=False))
        return 0
    if args.cmd == "colors":
        apply_colors(path)
        return 0
    if args.cmd == "autofit":
        autofit_columns(path)
        return 0
    if args.cmd == "heights":
        set_single_line_heights(path, args.height)
        return 0
    raise SystemExit(f"Unknown command {args.cmd}")


if __name__ == "__main__":
    raise SystemExit(main())
