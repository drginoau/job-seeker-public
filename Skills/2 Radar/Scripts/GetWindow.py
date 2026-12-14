#!/usr/bin/env python3
"""Compute the exact email scan window [start, end] from Data/Scan Cursor.json."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Paths import project_root, scan_cursor_path
from Lib.Window import cursor_last_end, join_window, load_cursor, local_zone, previous_day_window


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute the email scan window joined to Scan Cursor.json")
    parser.add_argument("--root", default="")
    parser.add_argument("--tz", default="", help="IANA timezone override (default: local timezone)")
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=1,
        help="Days to look back on the very first run when no cursor exists (default: 1)",
    )
    parser.add_argument("--now", default="", help="Optional ISO datetime override for testing")
    args = parser.parse_args(argv)

    root = Path(args.root) if args.root else project_root(ROOT)
    zone = local_zone(args.tz or None)
    now = datetime.fromisoformat(args.now).astimezone(zone) if args.now else datetime.now(zone)

    planned_start, planned_end = previous_day_window(now=now, tz=zone)
    cursor_file = scan_cursor_path(root)
    last_end = cursor_last_end(load_cursor(cursor_file))

    if last_end is None and args.lookback_days > 1:
        first_day = planned_end.date() - timedelta(days=args.lookback_days - 1)
        planned_start = datetime.combine(first_day, time.min, tzinfo=zone)

    start, end = join_window(planned_start, planned_end, last_end)
    payload = {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "date_label": end.date().isoformat(),
        "timezone": getattr(zone, "key", None) or str(zone),
        "resumed_from_cursor": last_end is not None,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
