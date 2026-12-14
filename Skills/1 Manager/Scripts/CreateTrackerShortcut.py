#!/usr/bin/env python3
"""Create a cross-platform shortcut/symlink to Data/Tracker.xlsx at a user-chosen folder."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Paths import project_root, tracker_path
from Lib.Shortcuts import create_shortcut


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a shortcut to Data/Tracker.xlsx")
    parser.add_argument("--root", default="")
    parser.add_argument("--dest", default="", help="Destination folder (default: ~/Desktop)")
    parser.add_argument("--name", default="Job Seeker Tracker.xlsx", help="Shortcut filename")
    args = parser.parse_args(argv)

    root = Path(args.root) if args.root else project_root(ROOT)
    target = tracker_path(root)
    dest_dir = Path(args.dest) if args.dest else (Path.home() / "Desktop")
    try:
        link = create_shortcut(target, dest_dir, name=args.name)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, "target": target.as_posix(), "shortcut": link.as_posix()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
