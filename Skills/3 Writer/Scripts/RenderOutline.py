#!/usr/bin/env python3
"""Render a filled Cover Letter review JSON into the fixed two-part English preview."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.Outline import OutlineError, render_outline
from Lib.Paths import project_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the chat review (Job Description, CV changes, Cover Letter) from JSON")
    parser.add_argument("--input", required=True, help="Path to the filled outline JSON")
    parser.add_argument("--output", default="", help="Optional output markdown path; default is stdout")
    parser.add_argument("--cv", default="", help="Path to master CV YAML (defaults to Profile/CV.yaml when cv block is present)")
    parser.add_argument("--jd", default="", help="Optional path to raw JD text file to verify bolded skill items")
    parser.add_argument("--banned", action="append", default=[], help="Previous company name; repeatable")
    parser.add_argument("--language", default="", help="zh or en; default from the JSON or Config.yaml")
    parser.add_argument("--root", default="")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else project_root(ROOT)
    source = Path(args.input)
    try:
        import json

        raw = json.loads(source.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SystemExit(f"Cannot read {source}: {exc}") from exc
    language = args.language or (raw.get("language") if isinstance(raw, dict) else "") or None
    language = config_language(root, language)

    cv_path: Path | None = None
    if args.cv:
        cv_path = Path(args.cv)
    elif isinstance(raw, dict) and raw.get("cv") is not None:
        default_cv = root / "Profile" / "CV.yaml"
        if default_cv.is_file():
            cv_path = default_cv

    jd_text: str | None = None
    if args.jd:
        jd_path = Path(args.jd)
        try:
            jd_text = jd_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise SystemExit(f"Cannot read JD file {jd_path}: {exc}") from exc

    try:
        text = render_outline(
            raw if isinstance(raw, dict) else source,
            language,
            cv_data=cv_path,
            banned_names=args.banned or None,
            jd_text=jd_text,
            root=root,
        )
    except OutlineError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
