#!/usr/bin/env python3
"""CLI for Data/Pending.md."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Paths import pending_path, project_root
from Lib.Pending import add_item, clear_item, open_items


def _path(args: argparse.Namespace) -> Path:
    if args.file:
        return Path(args.file)
    root = Path(args.root) if args.root else project_root(ROOT)
    return pending_path(root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Maintain Data/Pending.md")
    parser.add_argument("--root", default="")
    parser.add_argument("--file", default="")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="List open items as JSON")
    add = sub.add_parser("add", help="Add an item waiting for the user")
    add.add_argument("--ask", required=True)
    add.add_argument("--job-no", default="")
    add.add_argument("--status", default="")
    clr = sub.add_parser("clear", help="Mark an item done")
    clr.add_argument("--id", required=True)
    clr.add_argument("--result", default="done")
    args = parser.parse_args(argv)
    path = _path(args)
    if args.cmd == "list":
        print(json.dumps(open_items(path), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "add":
        print(add_item(path, ask=args.ask, job_no=args.job_no, status=args.status))
        return 0
    if args.cmd == "clear":
        clear_item(path, args.id, result=args.result)
        return 0
    raise SystemExit(f"Unknown command {args.cmd}")


if __name__ == "__main__":
    raise SystemExit(main())
