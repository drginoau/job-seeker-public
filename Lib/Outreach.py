"""Outreach helpers: skip agencies and councils; fill the user's draft template."""

from __future__ import annotations

import re
from pathlib import Path

HR_PATTERNS = (
    re.compile(r"\bhuman resources\b", re.I),
    re.compile(r"\b\s*hr\s*\b", re.I),
    re.compile(r"\brecruit(?:er|ing|ment)\b", re.I),
    re.compile(r"\btalent\b", re.I),
    re.compile(r"\bpeople (?:and|&) culture\b", re.I),
    re.compile(r"\bearly careers\b", re.I),
    re.compile(r"招聘", re.I),
    re.compile(r"人力资源", re.I),
)

AGENCY_PATTERNS = (
    re.compile(r"\brecruit(?:ment|ing)\b", re.I),
    re.compile(r"\bstaffing\b", re.I),
    re.compile(r"\blabou?r hire\b", re.I),
    re.compile(r"\btalent (?:agency|partner|solutions)\b", re.I),
    re.compile(r"\bplacement\b", re.I),
    re.compile(r"猎头", re.I),
    re.compile(r"劳务", re.I),
)

# "X City Council", "Shire of Y", "Borough of Z". Avoid flagging "Council" inside a street address alone.
COUNCIL_PATTERNS = (
    re.compile(r"\b(?:city|shire|borough|district|regional)\s+council\b", re.I),
    re.compile(r"\bcouncil of\b", re.I),
    re.compile(r"\bshire of\b", re.I),
    re.compile(r"市议会|市政厅|郡议会", re.I),
)

PLACEHOLDER_RE = re.compile(r"\[([A-Za-z][A-Za-z0-9 _/-]*)\]")


def is_hr_or_recruiter(title: str, name: str = "") -> bool:
    text = f"{title} {name}"
    return any(pattern.search(text) for pattern in HR_PATTERNS)


def is_recruitment_agency(company: str, extras: str = "") -> bool:
    text = f"{company} {extras}"
    return any(pattern.search(text) for pattern in AGENCY_PATTERNS)


def is_council(company: str, extras: str = "") -> bool:
    text = f"{company} {extras}"
    return any(pattern.search(text) for pattern in COUNCIL_PATTERNS)


def should_skip_company(company: str, extras: str = "") -> tuple[bool, str]:
    if is_recruitment_agency(company, extras):
        return True, "recruitment agency"
    if is_council(company, extras):
        return True, "council"
    return False, ""


def fill_template(template: str, values: dict[str, str]) -> str:
    """Replace [Placeholder] tokens. Unknown tokens are left in place."""
    # Accept several common spellings for the same field.
    aliases = {
        "name": ["name", "contact name", "their name", "first name"],
        "title": ["title", "their title", "role", "their role", "position"],
        "company": ["company", "company name", "organisation", "organization"],
        "job": ["job", "job title", "position title", "role title"],
        "your name": ["your name", "sender", "my name"],
        "your field": ["your field", "your background"],
    }
    lookup: dict[str, str] = {}
    for key, value in values.items():
        lookup[key.strip().lower()] = value
        for canon, names in aliases.items():
            if key.strip().lower() in names or key.strip().lower() == canon:
                for name in names:
                    lookup.setdefault(name, value)
                lookup.setdefault(canon, value)

    def repl(match: re.Match[str]) -> str:
        token = match.group(1).strip()
        value = lookup.get(token.lower())
        return value if value is not None else match.group(0)

    return PLACEHOLDER_RE.sub(repl, template)


def make_draft(
    template_path: Path,
    output_path: Path,
    values: dict[str, str],
) -> Path:
    if not template_path.is_file():
        raise FileNotFoundError(template_path)
    text = fill_template(template_path.read_text(encoding="utf-8"), values)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")
    return output_path
