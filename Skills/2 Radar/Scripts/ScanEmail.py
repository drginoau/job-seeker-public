#!/usr/bin/env python3
"""Scan a raw-email folder and print metadata as JSON."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Radar import scan_directory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True, help="Data/Jobs/Raw/<date>/")
    args = parser.parse_args(argv)
    files = scan_directory(Path(args.raw_dir))
    print(json.dumps([asdict(item) | {"body_html": "", "body_text": ""} for item in files], ensure_ascii=False, indent=2))
    print(f"# emails: {len(files)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
