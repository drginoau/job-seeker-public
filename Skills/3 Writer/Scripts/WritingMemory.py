#!/usr/bin/env python3
"""Query and update the 3 Writer writing memory bank and user writing preferences."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Paths import project_root
from Lib.WritingMemory import add_preference, lookup_bank, preferences_path, record_approved_outline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage 3 Writer reusable skill bullets and preferences")
    parser.add_argument("--root", default="")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="Print all saved skill bullets, summaries, and preferences")

    p_lookup = sub.add_parser("lookup", help="Search saved skill bullets and summaries by keyword")
    p_lookup.add_argument("--query", required=True)

    p_rec = sub.add_parser("record", help="Record an approved Outline.json into Writing Bank.json")
    p_rec.add_argument("--input", required=True)

    p_pref = sub.add_parser("add-pref", help="Record a standing preference in Data/Memory/Preferences.md")
    p_pref.add_argument("--rule", required=True)
    p_pref.add_argument("--source", default="")

    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)

    if args.cmd == "list":
        pref_file = preferences_path(root)
        prefs = pref_file.read_text(encoding="utf-8").strip() if pref_file.is_file() else ""
        payload = {"bank": lookup_bank(root), "preferences_md": prefs}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "lookup":
        print(json.dumps(lookup_bank(root, args.query), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "record":
        outline_path = Path(args.input)
        data = json.loads(outline_path.read_text(encoding="utf-8"))
        saved = record_approved_outline(root, data)
        print(saved)
        return 0

    if args.cmd == "add-pref":
        saved = add_preference(root, args.rule, source=args.source)
        print(saved)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
