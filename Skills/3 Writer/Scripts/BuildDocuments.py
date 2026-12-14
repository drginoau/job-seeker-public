#!/usr/bin/env python3
"""Write the highlighted CV and the one-page cover letter from the bot's choices."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.CV import build_application_documents, load_choices
from Lib.Docs import DocumentError
from Lib.Outline import OutlineError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write CV - <Company> (Highlighted).pdf and Cover Letter - <Company>.pdf"
    )
    parser.add_argument("--folder", required=True, help="Company folder the PDFs are written into")
    parser.add_argument("--choices", required=True, help="JSON or YAML of the bot's choices")
    parser.add_argument("--cv", default="", help="Base CV.yaml (default: CV Template/CV.yaml)")
    args = parser.parse_args(argv)
    try:
        choices = load_choices(args.choices)
        result = build_application_documents(choices, args.folder, cv_path=args.cv or None)
    except (DocumentError, OutlineError, OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(result["cv"])
    print(result["letter"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
