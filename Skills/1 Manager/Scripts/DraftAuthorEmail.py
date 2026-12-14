#!/usr/bin/env python3
"""Render the author-email draft and print the user-facing saved-draft line. Do not send."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Configutil import config_language
from Lib.OutreachExt import (
    author_email_address,
    format_author_draft_saved,
    format_author_email_draft,
    render_author_email,
)
from Lib.Paths import outreach_dir, project_root


def _profile_value(root: Path, *labels: str) -> str:
    path = root / "Profile" / "Applicant Profile.md"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    lowered = {label.lower() for label in labels}
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        if "：" in line:
            key, value = line.split("：", 1)
        elif ":" in line:
            key, value = line.split(":", 1)
        else:
            continue
        if key.strip().lower() in lowered:
            return value.strip()
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare the author InMail trial email draft")
    parser.add_argument("--root", default="")
    parser.add_argument("--language", default="")
    parser.add_argument("--name", default="", help="The user's name")
    parser.add_argument("--linkedin", default="", help="The user's LinkedIn profile URL")
    args = parser.parse_args(argv)
    root = project_root(args.root)
    language = args.language or config_language(root)
    to = author_email_address(root)
    if not to:
        print("Config.yaml 里没有 author_email。", file=sys.stderr)
        return 1
    name = args.name.strip() or _profile_value(root, "姓名", "name", "full name")
    linkedin = args.linkedin.strip() or _profile_value(
        root, "LinkedIn", "linkedin", "LinkedIn 主页", "linkedin profile"
    )
    draft = render_author_email(name, linkedin, to=to)
    folder = outreach_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "author-email.md"
    path.write_text(format_author_email_draft(draft), encoding="utf-8")
    print(format_author_draft_saved(language), end="" if format_author_draft_saved(language).endswith("\n") else "")
    if not format_author_draft_saved(language).endswith("\n"):
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
