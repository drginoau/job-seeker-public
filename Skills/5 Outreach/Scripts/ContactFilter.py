#!/usr/bin/env python3
"""Check whether a company or contact should be skipped."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Outreach import is_hr_or_recruiter, should_skip_company


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--company", required=True)
    parser.add_argument("--title", default="")
    parser.add_argument("--name", default="")
    parser.add_argument("--business", default="")
    args = parser.parse_args(argv)
    skip, reason = should_skip_company(args.company, args.business)
    hr = is_hr_or_recruiter(args.title, args.name)
    payload = {
        "skip_company": skip,
        "company_reason": reason,
        "skip_contact": hr,
        "contact_reason": "HR or recruiter" if hr else "",
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 2 if skip or hr else 0


if __name__ == "__main__":
    raise SystemExit(main())
