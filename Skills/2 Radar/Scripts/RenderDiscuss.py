#!/usr/bin/env python3
"""Render the user-facing discuss list after the assistant has filled the summaries."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Radar import RenderError, render_discuss


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True, help="Data/Jobs/Discuss <date>.json")
    args = parser.parse_args(argv)
    path = Path(args.file)
    try:
        text = render_discuss(path)
    except RenderError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
