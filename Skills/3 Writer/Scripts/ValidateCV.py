#!/usr/bin/env python3
"""Validate Profile/CV.yaml and print its skill group IDs and experience entry IDs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.CV import CVError, load_cv
from Lib.Paths import profile_dir, project_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a master CV YAML file")
    parser.add_argument("--cv", default="", help="Path to master CV YAML (default: Profile/CV.yaml)")
    parser.add_argument("--root", default="")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    cv_path = Path(args.cv) if args.cv else profile_dir(root) / "CV.yaml"
    try:
        master = load_cv(cv_path)
    except CVError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    summary = {
        "ok": True,
        "name": master["header"]["name"],
        "skill_groups": [{"id": g["id"], "label": g["label"], "count": len(g["items"])} for g in master["skills"]],
        "entries": [
            {
                "section": s["title"],
                "id": e["id"],
                "role": e["role"],
                "bullets": len(e["bullets"]),
            }
            for s in master["sections"]
            for e in s["entries"]
        ],
        "max_pages": master["layout"]["max_pages"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
