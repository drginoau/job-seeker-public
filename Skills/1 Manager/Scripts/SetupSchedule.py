#!/usr/bin/env python3
"""Preview or install the daily schedule from Config.yaml. Default is dry-run."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Paths import logs_dir, project_root
from Lib.Schedule import apply_plan, build_plan, write_preview


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Set up the daily job seeker schedule (dry-run by default)."
    )
    parser.add_argument("--root", default="")
    parser.add_argument("--platform", default="", help="darwin, win32, or linux (default: this computer)")
    parser.add_argument("--python", default="", help="Python executable the task should launch")
    parser.add_argument("--out", default="", help="Folder for preview files (dry-run)")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Write preview files only (default)")
    parser.add_argument("--apply", action="store_true", help="Install on this computer (Mac or Windows)")
    args = parser.parse_args(argv)

    root = Path(args.root) if args.root else project_root(ROOT)
    plan = build_plan(
        root,
        platform=args.platform or None,
        python=Path(args.python) if args.python else None,
    )
    if args.apply:
        apply_plan(plan, execute=True)
        print(json.dumps(plan.as_dict(), ensure_ascii=False, indent=2))
        return 0

    out = Path(args.out) if args.out else logs_dir(root) / "schedule-preview"
    written = write_preview(plan, out)
    print(json.dumps(plan.as_dict(), ensure_ascii=False, indent=2))
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
