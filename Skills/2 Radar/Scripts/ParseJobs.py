#!/usr/bin/env python3
"""Parse every job out of a raw-email folder and print JSON."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Radar import parse_all, scan_directory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True)
    args = parser.parse_args(argv)
    jobs = parse_all(scan_directory(Path(args.raw_dir)))
    print(json.dumps([job.as_dict() for job in jobs], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
