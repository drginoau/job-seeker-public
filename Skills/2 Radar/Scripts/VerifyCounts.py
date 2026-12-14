#!/usr/bin/env python3
"""Assert email / job / category counts. Exit 1 if they do not add up."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Radar import JobAd, VerificationError, verify_counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True, help="A Radar YYYY-MM-DD.json log")
    args = parser.parse_args(argv)
    payload = json.loads(Path(args.log).read_text(encoding="utf-8"))
    jobs = [JobAd(**{k: v for k, v in item.items() if k in JobAd.__dataclass_fields__}) for item in payload.get("jobs", [])]
    try:
        counts = verify_counts(
            email_count=payload.get("email_count", 0),
            extracted_count=payload.get("extracted_count", 0),
            unique_jobs=jobs,
            expected_emails=payload.get("email_count"),
            expected_extracted=payload.get("extracted_count"),
        )
    except VerificationError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(counts, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
