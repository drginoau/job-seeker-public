#!/usr/bin/env python3
"""Create unified cross-platform output shortcuts for Tracker, Cover Letters, and Outreach."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.Paths import project_root
from Lib.Shortcuts import (
    create_output_shortcuts,
    format_shortcut_ask,
    format_shortcut_created,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create unified output shortcuts")
    parser.add_argument("--root", default="")
    parser.add_argument("--dest", default="", help="Destination folder (default: ~/Desktop)")
    parser.add_argument("--language", default="", help="zh or en")
    parser.add_argument("--include-outreach", action="store_true", help="Always create outreach shortcut")
    parser.add_argument("--no-outreach", action="store_true", help="Skip outreach shortcut")
    parser.add_argument("--ask-only", action="store_true", help="Print only the localized ask prompt")
    parser.add_argument("--json", action="store_true", help="Print JSON output instead of localized text")
    args = parser.parse_args(argv)

    root = Path(args.root) if args.root else project_root(ROOT)
    lang = args.language.strip() or config_language(root)

    if args.ask_only:
        print(format_shortcut_ask(lang))
        return 0

    include_outreach: bool | None = None
    if args.include_outreach:
        include_outreach = True
    elif args.no_outreach:
        include_outreach = False

    dest_dir = Path(args.dest) if args.dest else (Path.home() / "Desktop")
    try:
        result = create_output_shortcuts(
            root=root,
            dest_dir=dest_dir,
            include_outreach=include_outreach,
            save_config=True,
        )
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(format_shortcut_created(result["dest_dir"], result["shortcuts"], lang))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
