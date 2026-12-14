#!/usr/bin/env python3
"""Check word counts, leftover placeholders, banned company names, and page count."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Docs import check_letter


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--letter", required=True, help="Cover letter text file")
    parser.add_argument("--pdf", default="", help="Optional PDF to check page count")
    parser.add_argument("--banned", action="append", default=[], help="Previous company name; repeatable")
    parser.add_argument("--banned-file", default="", help="Optional file, one banned name per line")
    args = parser.parse_args(argv)
    banned = list(args.banned)
    if args.banned_file:
        banned.extend(
            line.strip()
            for line in Path(args.banned_file).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        )
    text = Path(args.letter).read_text(encoding="utf-8")
    pdf = Path(args.pdf) if args.pdf else None
    result = check_letter(text, banned_names=banned, pdf_path=pdf)
    print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
