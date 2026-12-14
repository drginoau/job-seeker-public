"""Tailor a CV and write application PDFs.

Two pipelines share this module.

The highlighted-document pipeline (build_application_documents) takes a
choices file plus CV Template/CV.yaml, reorders skill rows and experience
bullets, and writes the highlighted CV and the one-page cover letter.

The master-CV pipeline (validate_master_cv, apply_cv_choices, build_cv_pdf)
takes Profile/CV.yaml or Templates/CV.yaml, checks tailoring choices, and
writes a clean CV PDF.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from Lib.Configutil import language_code
from Lib.Docs import (
    PLACEHOLDER_RE,
    DocumentError,
    build_cover_letter_pdf,
    check_letter,
    pdf_page_count,
)
from Lib.Paths import project_root
from Lib.Textutil import sentence_count, short_company_name


DEFAULT_SKILL_ORDER = (
    "Structural Analysis & Design",
    "Drafting & Modelling",
    "Estimating",
    "Data Analysis",
    "Working Rights & Licences",
)
NEVER_BOLD_ROWS = {"Data Analysis", "Drafting & Modelling"}
WORKING_RIGHTS_LABEL = "Working Rights & Licences"
WORKING_RIGHTS_ORDER = (
    "Full working rights",
    "Full VIC driver licence",
    "Working with Children Check (WWCC)",
)
AUTOCAD_ITEM = "autocad (autolisp)"

_SOURCE_BRACKET = re.compile(r"\((?:Point|Points)\s+[^()]*\bin\s+[^()]+\)", re.I)
_UNIVERSITY = re.compile(r"\b(?:university|universities)\b", re.I)
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b|\byears?\b", re.I)
_AUTOCAD_REQUEST = re.compile(r"autocad(?:\s*\(autolisp\))?", re.I)

_renderer = None


def load_choices(path: Path | str) -> dict[str, Any]:
    file = Path(path)
    raw = file.read_text(encoding="utf-8")
    if file.suffix.lower() == ".json":
        data = json.loads(raw)
    else:
        data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise DocumentError("Choices file must be a JSON or YAML object")
    return data


def validate_summary(text: str) -> str:
    """Return the summary as one paragraph, or raise DocumentError."""
    raw = " ".join((text or "").split())
    if not raw:
        raise DocumentError("Summary is empty")
    count = sentence_count(raw)
    if count < 3 or count > 4:
        raise DocumentError(f"Summary has {count} sentences; expected 3–4")
    if "*" in raw:
        raise DocumentError("Summary must not contain '*'")
    if _YEAR.search(raw):
        raise DocumentError("Summary must not contain years")
    if re.search(r"\brecent\b", raw, re.I):
        raise DocumentError("Summary must not contain 'recent'")
    if _UNIVERSITY.search(raw):
        raise DocumentError("Summary must not contain a university name")
    if re.search(r"Victorian", raw, re.I):
        raise DocumentError("Use 'VIC' not 'Victorian'")
    for match in re.finditer(r"council", raw, re.I):
        if match.group() != "council":
            raise DocumentError("Write 'council' in lowercase")
    body = _SOURCE_BRACKET.sub(" ", raw)
    if re.search(r"\bNorthwind\b", body):
        raise DocumentError(
            "Summary must not contain 'Northwind' outside a source bracket such as '(Point 1 in Northwind)'"
        )
    if re.search(r"\d", body):
        raise DocumentError("Summary must not contain digits")
    return raw


def bullet_text(bullet: Any) -> str:
    if isinstance(bullet, str):
        return bullet
    if isinstance(bullet, dict) and bullet.get("text"):
        return str(bullet["text"])
    raise DocumentError("Unreadable CV bullet")


def _plain_item(item: Any) -> str:
    text = str(item).strip()
    if text.startswith("**") and text.endswith("**") and len(text) > 4:
        return text[2:-2]
    return text


def _norm(text: str) -> str:
    return " ".join(text.split()).lower()


def _str_list(value: Any, label: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        raise DocumentError(f"{label} must be a list")
    return [str(item).strip() for item in value if str(item).strip()]


def order_skill_rows(lines: list[dict[str, Any]], hard: list[str], role: list[str]) -> list[dict[str, Any]]:
    by: dict[str, dict[str, Any]] = {}
    original: list[str] = []
    for line in lines:
        label = str(line.get("label") or "").strip()
        if not label:
            raise DocumentError("Skill row is missing a label")
        if label in by:
            raise DocumentError(f"Duplicate skill row: {label}")
        copied = dict(line)
        copied["label"] = label
        copied["items"] = list(line.get("items") or [])
        by[label] = copied
        original.append(label)

    used: list[str] = []

    def take(group: list[str], kind: str) -> None:
        for label in group:
            if label not in by:
                raise DocumentError(f"Unknown skill row ({kind}): {label}")
            if label in used:
                raise DocumentError(f"Skill row listed twice: {label}")
            used.append(label)

    take(hard, "hard requirement")
    take(role, "role requirement")
    rest = [label for label in DEFAULT_SKILL_ORDER if label in by and label not in used]
    rest += [label for label in original if label not in used and label not in rest]
    return [by[label] for label in used + rest]


def canonical_working_rights(items: list[Any]) -> list[str]:
    by: dict[str, str] = {}
    for item in items:
        plain = _plain_item(item)
        by[_norm(plain)] = plain
    ordered: list[str] = []
    for canon in WORKING_RIGHTS_ORDER:
        key = _norm(canon)
        if key not in by:
            raise DocumentError(f"Working Rights row is missing '{canon}'")
        ordered.append(by[key])
    canon_keys = {_norm(item) for item in WORKING_RIGHTS_ORDER}
    extras = [plain for plain in (_plain_item(item) for item in items) if _norm(plain) not in canon_keys]
    if extras:
        raise DocumentError("Working Rights row has unexpected items: " + ", ".join(extras))
    return ordered


def _is_autocad(name: str) -> bool:
    return bool(_AUTOCAD_REQUEST.fullmatch(name.strip()))


def _find_item(lines: list[dict[str, Any]], name: str) -> tuple[int, str] | None:
    needle = AUTOCAD_ITEM if _is_autocad(name) else _norm(name)
    for index, line in enumerate(lines):
        for item in line["items"]:
            plain = _plain_item(item)
            if _norm(plain) == needle:
                return index, plain
    return None


def apply_skill_bold(lines: list[dict[str, Any]], bold_items: list[str], jd: str = "") -> None:
    labels = {line["label"] for line in lines}
    requests: list[tuple[int, str]] = []
    names = list(bold_items)
    if re.search(r"\bAutoCAD\b", jd) and not any(_is_autocad(name) for name in names):
        names.append("AutoCAD")
    for name in names:
        bare = name.strip("*").strip()
        if bare in labels or name in labels:
            raise DocumentError(f"Skill row labels are never bold ({name})")
        found = _find_item(lines, name)
        if found is None:
            raise DocumentError(f"Unknown skill item: {name}")
        index, plain = found
        label = lines[index]["label"]
        if label in NEVER_BOLD_ROWS and _norm(plain) != AUTOCAD_ITEM:
            raise DocumentError(f"{label} row is never bold ({plain})")
        requests.append((index, plain))
    wanted: dict[int, set[str]] = {}
    for index, plain in requests:
        wanted.setdefault(index, set()).add(_norm(plain))
    for index, line in enumerate(lines):
        want = wanted.get(index, set())
        marked: list[str] = []
        for item in line["items"]:
            plain = _plain_item(item)
            if _norm(plain) in want:
                marked.append(f"**{plain}**")
            else:
                marked.append(plain)
        bold = [item for item in marked if item.startswith("**")]
        plain_items = [item for item in marked if not item.startswith("**")]
        line["items"] = bold + plain_items
        line["highlight"] = True
        if "**" in line["label"]:
            raise DocumentError(f"Skill row labels are never bold ({line['label']})")


def place_internships(sections: list[Any]) -> list[Any]:
    items = list(sections)
    intern_index = None
    for index, section in enumerate(items):
        if isinstance(section, dict) and str(section.get("title") or "").strip().lower() in {"internship", "internships"}:
            intern_index = index
            break
    if intern_index is None:
        raise DocumentError("CV is missing an Internships section")
    intern = dict(items.pop(intern_index))
    intern["title"] = "Internships"
    academic = education = None
    for index, section in enumerate(items):
        if not isinstance(section, dict):
            continue
        title = str(section.get("title") or "")
        if academic is None and title.lower().startswith("academic"):
            academic = index
        if education is None and title.lower() == "education":
            education = index
    if academic is None or education is None or education < academic:
        raise DocumentError("Internships must sit after Academic and before Education")
    items.insert(academic + 1, intern)
    order = [str(section.get("title") or "") for section in items if isinstance(section, dict)]
    academic_at = next(i for i, title in enumerate(order) if title.lower().startswith("academic"))
    if not (academic_at < order.index("Internships") < order.index("Education")):
        raise DocumentError("Internships must sit after Academic and before Education")
    return items


def reorder_experience(sections: list[Any], matched: list[str]) -> list[Any]:
    """Move matched bullets to the top of their entry. Both groups keep their original order."""
    keys = [_norm(item) for item in matched]
    seen: set[str] = set()
    for section in sections:
        if not isinstance(section, dict):
            continue
        for entry in section.get("entries") or []:
            bullets = list(entry.get("bullets") or [])
            top: list[Any] = []
            rest: list[Any] = []
            for bullet in bullets:
                text = bullet_text(bullet)
                if "**" in text:
                    raise DocumentError("Experience bullets are never bold")
                key = _norm(text)
                if key in keys:
                    seen.add(key)
                    if isinstance(bullet, str):
                        top.append({"text": bullet, "highlight": True})
                    else:
                        copied = dict(bullet)
                        copied["highlight"] = True
                        top.append(copied)
                else:
                    rest.append(bullet)
            entry["bullets"] = top + rest
    missing = [raw for raw in matched if _norm(raw) not in seen]
    if missing:
        raise DocumentError("Matched bullet not found in the CV: " + missing[0][:120])
    return sections


def tailor_cv(base: dict[str, Any], choices: dict[str, Any]) -> dict[str, Any]:
    data = copy.deepcopy(base)
    data["summary"] = validate_summary(str(choices.get("summary") or ""))
    data["summary_highlight"] = True
    data["skills_under_summary"] = True
    hard = _str_list(choices.get("hard_rows"), "hard_rows")
    role = _str_list(choices.get("role_rows"), "role_rows")
    bold = _str_list(choices.get("bold_items"), "bold_items")
    matched = _str_list(choices.get("matched_bullets"), "matched_bullets")
    jd = str(choices.get("jd") or choices.get("jd_text") or "")
    lines = order_skill_rows(data["skills"]["lines"], hard, role)
    for line in lines:
        if line["label"] == WORKING_RIGHTS_LABEL:
            line["items"] = canonical_working_rights(line["items"])
        else:
            line["items"] = [_plain_item(item) for item in line["items"]]
    apply_skill_bold(lines, bold, jd)
    data["skills"]["lines"] = lines
    data["sections"] = place_internships(data["sections"])
    data["sections"] = reorder_experience(data["sections"], matched)
    return data


def last_company_names(cv: dict[str, Any]) -> list[str]:
    """Name of the most recent employer, plus its first word (Northwind Construction -> Northwind)."""
    org = ""
    for section in cv.get("sections") or []:
        if isinstance(section, dict) and section.get("title") == "Professional Experience":
            entries = section.get("entries") or []
            if entries:
                org = str(entries[0].get("org") or "").strip()
            break
    if not org:
        return []
    names = [org]
    first = org.split()[0].strip("(),")
    generic = {"the", "city", "university", "institute", "group", "company"}
    if len(first) >= 3 and first.lower() not in generic and first.lower() != org.lower():
        names.append(first)
    return names


def _cv_renderer():
    global _renderer
    if _renderer is None:
        path = project_root() / "CV Template" / "Render.py"
        spec = importlib.util.spec_from_file_location("CV Template_render", path)
        if spec is None or spec.loader is None:
            raise DocumentError(f"Cannot load CV renderer at {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _renderer = module
    return _renderer


def render_highlighted_cv(data: dict[str, Any], path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _cv_renderer().render(data, str(path), True, True)
    return path


def cv_pdf_name(company: str) -> str:
    return f"CV - {short_company_name(company)} (Highlighted).pdf"


def letter_pdf_name(company: str) -> str:
    return f"Cover Letter - {short_company_name(company)}.pdf"


def build_application_documents(
    choices: dict[str, Any],
    folder: Path | str,
    cv_path: Path | str | None = None,
) -> dict[str, Any]:
    """Write the highlighted CV and the one-page cover letter into folder."""
    # Lazy import: Lib.Letter imports this module while it is loading.
    from Lib.Letter import render_cover_letter, validate_documents_letter

    company = str(choices.get("company") or "").strip()
    if not company:
        raise DocumentError("Missing company")
    base_path = Path(cv_path) if cv_path else project_root() / "CV Template" / "CV.yaml"
    base = load_cv(base_path)
    tailored = tailor_cv(base, choices)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    cv_out = folder / cv_pdf_name(company)
    render_highlighted_cv(tailored, cv_out)
    text = render_cover_letter(choices, for_documents=True)
    banned = last_company_names(base)
    validate_documents_letter(text, banned)
    letter_out = folder / letter_pdf_name(company)
    build_cover_letter_pdf(text, letter_out, candidate_name=str(choices.get("name") or ""))
    result = check_letter(text, banned_names=banned, pdf_path=letter_out)
    if not result.ok:
        raise DocumentError("Cover letter failed checks:\n" + "\n".join(result.errors))
    return {"cv": cv_out, "letter": letter_out, "text": text, "cv_data": tailored}


MIN_SUMMARY_SENTENCES = 3
MAX_SUMMARY_SENTENCES = 4
MAX_SUMMARY_WORDS = 130
DEFAULT_MAX_PAGES = 2

_PAREN_RE = re.compile(r"\([^)]*\)")


class CVError(ValueError):
    """Master CV or tailoring choices are invalid or violate a hard rule."""


@dataclass
class CVCheckResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    page_count: int | None = None
    max_pages: int = DEFAULT_MAX_PAGES

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "page_count": self.page_count,
            "max_pages": self.max_pages,
        }


def _word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", text or ""))


def _escape(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _is_highlighted_template(raw: dict[str, Any]) -> bool:
    """True for CV Template/CV.yaml and the highlighted-document fixtures."""
    skills = raw.get("skills")
    return isinstance(skills, dict) and isinstance(skills.get("lines"), list)


def load_cv(source: Path | str | dict[str, Any]) -> dict[str, Any]:
    """Load a master CV, or a highlighted-template CV YAML file.

    Dicts and master-CV files are validated. Files shaped like
    CV Template/CV.yaml (a skills.lines mapping) are returned as loaded so
    the highlighted-document pipeline can tailor them.
    """
    if isinstance(source, dict):
        return validate_master_cv(source)
    path = Path(source)
    if not path.is_file():
        raise CVError(f"Master CV file not found: {path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise CVError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise DocumentError(f"CV YAML must be a mapping: {path}")
    if _is_highlighted_template(raw):
        return raw
    return validate_master_cv(raw)


def validate_master_cv(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize the master CV schema."""
    errors: list[str] = []

    header_raw = raw.get("header")
    if not isinstance(header_raw, dict):
        errors.append("Missing header mapping")
        header_raw = {}
    name = str(header_raw.get("name") or "").strip()
    if not name:
        errors.append("Missing header.name")
    links_raw = header_raw.get("links") or []
    if isinstance(links_raw, str):
        links_raw = [links_raw]
    links = [str(item).strip() for item in links_raw if str(item).strip()]
    header = {
        "name": name,
        "location": str(header_raw.get("location") or "").strip(),
        "phone": str(header_raw.get("phone") or "").strip(),
        "email": str(header_raw.get("email") or "").strip(),
        "links": links,
    }

    summary = str(raw.get("summary") or "").strip()

    skills_raw = raw.get("skills")
    skills: list[dict[str, Any]] = []
    seen_skill_ids: set[str] = set()
    if not isinstance(skills_raw, list) or not skills_raw:
        errors.append("Master CV must define at least one skill group under skills")
    else:
        for idx, grp in enumerate(skills_raw, start=1):
            if not isinstance(grp, dict):
                errors.append(f"skills[{idx}] must be a mapping")
                continue
            gid = str(grp.get("id") or "").strip()
            label = str(grp.get("label") or "").strip()
            if not gid:
                errors.append(f"skills[{idx}] is missing id")
            elif gid in seen_skill_ids:
                errors.append(f"Duplicate skill group id: {gid}")
            else:
                seen_skill_ids.add(gid)
            if not label:
                errors.append(f"skills[{idx}] ({gid or idx}) is missing label")
            items_raw = grp.get("items")
            if not isinstance(items_raw, list) or not items_raw:
                errors.append(f"Skill group {gid or idx} must have a non-empty items list")
                items: list[str] = []
            else:
                items = [str(it).strip() for it in items_raw if str(it).strip()]
                if not items:
                    errors.append(f"Skill group {gid or idx} has no non-empty items")
            no_bold = bool(grp.get("no_bold", False))
            exc_raw = grp.get("bold_exceptions") or []
            if isinstance(exc_raw, str):
                exc_raw = [exc_raw]
            bold_exceptions = [str(it).strip() for it in exc_raw if str(it).strip()]
            skills.append(
                {
                    "id": gid,
                    "label": label,
                    "items": items,
                    "no_bold": no_bold,
                    "bold_exceptions": bold_exceptions,
                }
            )

    sections_raw = raw.get("sections")
    sections: list[dict[str, Any]] = []
    seen_entry_ids: set[str] = set()
    if not isinstance(sections_raw, list) or not sections_raw:
        errors.append("Master CV must define at least one section under sections")
    else:
        for s_idx, sec in enumerate(sections_raw, start=1):
            if not isinstance(sec, dict):
                errors.append(f"sections[{s_idx}] must be a mapping")
                continue
            title = str(sec.get("title") or "").strip()
            if not title:
                errors.append(f"sections[{s_idx}] is missing title")
            plain_text = str(sec.get("text") or "").strip()
            entries_raw = sec.get("entries")
            if plain_text and not entries_raw:
                sections.append({"title": title, "text": plain_text, "entries": []})
                continue
            if not isinstance(entries_raw, list) or not entries_raw:
                errors.append(f"Section {title or s_idx} must have at least one entry")
                entries: list[dict[str, Any]] = []
            else:
                entries = []
                for e_idx, entry in enumerate(entries_raw, start=1):
                    if not isinstance(entry, dict):
                        errors.append(f"Section {title or s_idx} entry {e_idx} must be a mapping")
                        continue
                    eid = str(entry.get("id") or "").strip()
                    role = str(entry.get("role") or "").strip()
                    if not eid:
                        errors.append(f"Section {title or s_idx} entry {e_idx} is missing id")
                    elif eid in seen_entry_ids:
                        errors.append(f"Duplicate entry id: {eid}")
                    else:
                        seen_entry_ids.add(eid)
                    if not role:
                        errors.append(f"Entry {eid or e_idx} is missing role")
                    bullets_raw = entry.get("bullets") or []
                    if not isinstance(bullets_raw, list):
                        errors.append(f"Entry {eid or e_idx} bullets must be a list")
                        bullets: list[str] = []
                    else:
                        bullets = [str(b).strip() for b in bullets_raw if str(b).strip()]
                    entries.append(
                        {
                            "id": eid,
                            "role": role,
                            "organisation": str(entry.get("organisation") or entry.get("company") or "").strip(),
                            "location": str(entry.get("location") or "").strip(),
                            "dates": str(entry.get("dates") or "").strip(),
                            "bullets": bullets,
                        }
                    )
            sec_out: dict[str, Any] = {"title": title, "entries": entries}
            if plain_text:
                sec_out["text"] = plain_text
            sections.append(sec_out)

    layout_raw = raw.get("layout") if isinstance(raw.get("layout"), dict) else {}
    max_pages = layout_raw.get("max_pages", DEFAULT_MAX_PAGES)
    try:
        max_pages = int(max_pages)
        if max_pages < 1:
            raise ValueError
    except (TypeError, ValueError):
        errors.append("layout.max_pages must be a positive integer")
        max_pages = DEFAULT_MAX_PAGES

    style_raw = raw.get("style") if isinstance(raw.get("style"), dict) else {}
    style = {
        "preset": str(style_raw.get("preset") or "classic_word").strip(),
        "font": str(style_raw.get("font") or "Helvetica").strip(),
        "margin_left_pt": float(style_raw.get("margin_left_pt", 90.0)),
        "margin_right_pt": float(style_raw.get("margin_right_pt", 90.0)),
        "header_align": str(style_raw.get("header_align") or "center").strip().lower(),
        "heading_case": str(style_raw.get("heading_case") or "as_is").strip().lower(),
        "skills_bullets": bool(style_raw.get("skills_bullets", True)),
        "skills_trailing_period": bool(style_raw.get("skills_trailing_period", True)),
        "entry_layout": str(style_raw.get("entry_layout") or "two_line").strip().lower(),
        "justify": bool(style_raw.get("justify", True)),
        "page_numbers": bool(style_raw.get("page_numbers", True)),
        "split_entries": bool(style_raw.get("split_entries", True)),
    }
    skills_title = str(
        raw.get("skills_title") or style_raw.get("skills_title") or "Skills"
    ).strip() or "Skills"

    if errors:
        raise CVError("Invalid master CV:\n" + "\n".join(errors))

    return {
        "header": header,
        "summary": summary,
        "skills_title": skills_title,
        "skills": skills,
        "sections": sections,
        "layout": {"max_pages": max_pages},
        "style": style,
    }


def _resolve_group_id(name: str, skills: list[dict[str, Any]]) -> str | None:
    target = str(name or "").strip().lower()
    for grp in skills:
        if grp["id"].lower() == target or grp["label"].lower() == target:
            return grp["id"]
    return None


def _find_skill_item(
    item_name: str,
    skills: list[dict[str, Any]],
    *,
    group_id: str | None = None,
) -> tuple[str, str] | None:
    target = str(item_name or "").strip().lower()
    if not target:
        return None
    for grp in skills:
        if group_id and grp["id"] != group_id:
            continue
        for item in grp["items"]:
            if item.lower() == target:
                return grp["id"], item
    return None


def _item_mentioned_in_jd(item: str, jd_text: str) -> bool:
    """Check if the skill item (or its core token before parentheses) appears in the JD."""
    haystack = jd_text.lower()
    full = item.strip().lower()
    if full and full in haystack:
        return True
    base = re.split(r"\s*\(", item, maxsplit=1)[0].strip().lower()
    if base and len(base) >= 2 and base in haystack:
        return True
    return False


def validate_cv_choices(
    cv_data: dict[str, Any],
    choices: dict[str, Any],
    *,
    banned_names: list[str] | None = None,
    jd_text: str | None = None,
) -> dict[str, Any]:
    """Validate AI tailoring choices against the master CV and hard rules."""
    if not isinstance(choices, dict):
        raise CVError("cv choices must be an object")

    master = validate_master_cv(cv_data)
    skills = master["skills"]
    group_by_id = {grp["id"]: grp for grp in skills}
    entries_by_id: dict[str, dict[str, Any]] = {}
    for sec in master["sections"]:
        for entry in sec["entries"]:
            entries_by_id[entry["id"]] = entry

    errors: list[str] = []

    # 1. Summary checks
    summary = str(choices.get("summary") or "").strip()
    if not summary:
        errors.append("cv.summary is missing")
    else:
        if "\n" in summary or "\r" in summary:
            errors.append("cv.summary must be a single paragraph (no line breaks)")
        scount = sentence_count(summary)
        if scount < MIN_SUMMARY_SENTENCES or scount > MAX_SUMMARY_SENTENCES:
            errors.append(
                f"cv.summary has {scount} sentences; expected {MIN_SUMMARY_SENTENCES}–{MAX_SUMMARY_SENTENCES}"
            )
        wcount = _word_count(summary)
        if wcount > MAX_SUMMARY_WORDS:
            errors.append(f"cv.summary has {wcount} words; maximum is {MAX_SUMMARY_WORDS}")
        placeholders = PLACEHOLDER_RE.findall(summary)
        if placeholders:
            errors.append(f"cv.summary contains unreplaced placeholder(s): {', '.join(sorted(set(placeholders)))}")
        if banned_names:
            body_no_parens = _PAREN_RE.sub("", summary)
            for banned in banned_names:
                b = str(banned or "").strip()
                if b and re.search(rf"\b{re.escape(b)}\b", body_no_parens, re.I):
                    errors.append(f"cv.summary body must not contain banned name: {b}")

    # 2. Skills group ordering checks
    raw_hard = choices.get("hard_skill_groups") or []
    raw_role = choices.get("role_skill_groups") or []
    if isinstance(raw_hard, str):
        raw_hard = [raw_hard]
    if isinstance(raw_role, str):
        raw_role = [raw_role]
    if not isinstance(raw_hard, list):
        errors.append("cv.hard_skill_groups must be a list")
        raw_hard = []
    if not isinstance(raw_role, list):
        errors.append("cv.role_skill_groups must be a list")
        raw_role = []

    hard_ids: list[str] = []
    for g in raw_hard:
        gid = _resolve_group_id(str(g), skills)
        if gid is None:
            errors.append(f"Unknown skill group in hard_skill_groups: {g}")
        elif gid in hard_ids:
            errors.append(f"Duplicate skill group in hard_skill_groups: {gid}")
        else:
            hard_ids.append(gid)

    role_ids: list[str] = []
    for g in raw_role:
        gid = _resolve_group_id(str(g), skills)
        if gid is None:
            errors.append(f"Unknown skill group in role_skill_groups: {g}")
        elif gid in hard_ids:
            errors.append(f"Skill group {gid} cannot appear in both hard_skill_groups and role_skill_groups")
        elif gid in role_ids:
            errors.append(f"Duplicate skill group in role_skill_groups: {gid}")
        else:
            role_ids.append(gid)

    # 3. Bolded skill items checks
    raw_bold = choices.get("bold_skills") or {}
    bold_by_group: dict[str, list[str]] = {}

    def _add_bold(target_gid: str | None, item_str: str) -> None:
        found = _find_skill_item(item_str, skills, group_id=target_gid)
        if found is None:
            scope = f" in group {target_gid}" if target_gid else ""
            errors.append(f"Skill item to bold not found in master CV{scope}: {item_str}")
            return
        gid, canonical = found
        grp = group_by_id[gid]
        if grp["no_bold"]:
            allowed = {e.lower() for e in grp["bold_exceptions"]}
            if canonical.lower() not in allowed:
                errors.append(f"Skill group '{grp['label']}' does not allow bolding '{canonical}'")
                return
        if jd_text and not _item_mentioned_in_jd(canonical, jd_text):
            errors.append(f"Bolded skill '{canonical}' does not appear in the job description text")
            return
        bucket = bold_by_group.setdefault(gid, [])
        if canonical not in bucket:
            bucket.append(canonical)

    if isinstance(raw_bold, list):
        for item in raw_bold:
            _add_bold(None, str(item))
    elif isinstance(raw_bold, dict):
        for gkey, items in raw_bold.items():
            gid = _resolve_group_id(str(gkey), skills)
            if gid is None:
                errors.append(f"Unknown skill group in bold_skills: {gkey}")
                continue
            if isinstance(items, str):
                items = [items]
            if not isinstance(items, list):
                errors.append(f"bold_skills[{gkey}] must be a list")
                continue
            for item in items:
                _add_bold(gid, str(item))
    else:
        errors.append("cv.bold_skills must be a list or mapping")

    # 4. Pinned experience bullet indices checks
    raw_pinned = choices.get("pinned_bullets") or {}
    pinned_by_entry: dict[str, list[int]] = {}
    if not isinstance(raw_pinned, dict):
        errors.append("cv.pinned_bullets must be a mapping of entry_id -> list of 1-based bullet numbers")
    else:
        for eid, indices in raw_pinned.items():
            eid_str = str(eid).strip()
            if eid_str not in entries_by_id:
                errors.append(f"Unknown entry id in pinned_bullets: {eid_str}")
                continue
            if not isinstance(indices, list):
                errors.append(f"pinned_bullets[{eid_str}] must be a list of 1-based integers")
                continue
            max_idx = len(entries_by_id[eid_str]["bullets"])
            seen: list[int] = []
            for raw_idx in indices:
                if isinstance(raw_idx, bool) or not isinstance(raw_idx, int):
                    errors.append(f"pinned_bullets[{eid_str}] contains non-integer index: {raw_idx!r}")
                    continue
                if raw_idx < 1 or raw_idx > max_idx:
                    errors.append(
                        f"pinned_bullets[{eid_str}] index {raw_idx} out of range (1..{max_idx})"
                    )
                    continue
                if raw_idx in seen:
                    errors.append(f"Duplicate bullet index {raw_idx} in pinned_bullets[{eid_str}]")
                    continue
                seen.append(raw_idx)
            if seen:
                pinned_by_entry[eid_str] = seen

    if errors:
        raise CVError("Invalid CV choices:\n" + "\n".join(errors))

    return {
        "summary": summary,
        "hard_skill_groups": hard_ids,
        "role_skill_groups": role_ids,
        "bold_skills": bold_by_group,
        "pinned_bullets": pinned_by_entry,
    }


_CITATION_RE = re.compile(
    r"\s*[（(]\s*Points?\s+\d+(?:\s*(?:,|&|and|、|-|–)\s*\d+)*\s+in\s+[^)）]+[)）]",
    re.I,
)


def strip_review_citations(text: str) -> str:
    """Remove inline review citations like '(Point 3 in Northwind)' before rendering the final CV PDF."""
    if not text:
        return ""
    cleaned = _CITATION_RE.sub("", text)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


def apply_cv_choices(
    cv_data: dict[str, Any],
    choices: dict[str, Any],
    *,
    banned_names: list[str] | None = None,
    jd_text: str | None = None,
) -> dict[str, Any]:
    """Deterministically build the tailored CV data structure from master CV + choices."""
    master = validate_master_cv(cv_data)
    clean = validate_cv_choices(master, choices, banned_names=banned_names, jd_text=jd_text)

    # Order skill groups: hard -> role -> remaining in original master order
    group_by_id = {grp["id"]: grp for grp in master["skills"]}
    ordered_ids: list[str] = []
    for gid in clean["hard_skill_groups"] + clean["role_skill_groups"]:
        if gid not in ordered_ids:
            ordered_ids.append(gid)
    for grp in master["skills"]:
        if grp["id"] not in ordered_ids:
            ordered_ids.append(grp["id"])

    tailored_skills: list[dict[str, Any]] = []
    for gid in ordered_ids:
        grp = group_by_id[gid]
        bold_set = set(clean["bold_skills"].get(gid, []))
        # Move bolded items to the front (keeping relative master order), then unbolded items.
        bold_items = [{"text": it, "bold": True} for it in grp["items"] if it in bold_set]
        plain_items = [{"text": it, "bold": False} for it in grp["items"] if it not in bold_set]
        tailored_skills.append(
            {
                "id": grp["id"],
                "label": grp["label"],
                "items": bold_items + plain_items,
            }
        )

    # Reorder bullets inside each entry only; preserve section/entry order & exact bullet text.
    tailored_sections: list[dict[str, Any]] = []
    pinned_preview: list[dict[str, Any]] = []
    for sec in master["sections"]:
        new_entries: list[dict[str, Any]] = []
        for entry in sec["entries"]:
            eid = entry["id"]
            bullets = list(entry["bullets"])
            pinned_set = set(clean["pinned_bullets"].get(eid, []))
            # Preserve relative order within pinned group and within unpinned group.
            pinned_texts = [b for idx, b in enumerate(bullets, start=1) if idx in pinned_set]
            rest_texts = [b for idx, b in enumerate(bullets, start=1) if idx not in pinned_set]
            if pinned_texts:
                pinned_preview.append(
                    {
                        "entry_id": eid,
                        "role": entry["role"],
                        "organisation": entry["organisation"],
                        "bullets": pinned_texts,
                    }
                )
            new_entries.append(
                {
                    "id": eid,
                    "role": entry["role"],
                    "organisation": entry["organisation"],
                    "location": entry["location"],
                    "dates": entry["dates"],
                    "bullets": pinned_texts + rest_texts,
                }
            )
        sec_dict: dict[str, Any] = {"title": sec["title"], "entries": new_entries}
        if sec.get("text"):
            sec_dict["text"] = sec["text"]
        tailored_sections.append(sec_dict)

    order_note = str(choices.get("experience_order_note") or "").strip()
    pdf_summary = strip_review_citations(clean["summary"])
    return {
        "header": dict(master["header"]),
        "summary": pdf_summary,
        "skills_title": master.get("skills_title", "Skills"),
        "skills": tailored_skills,
        "sections": tailored_sections,
        "layout": dict(master["layout"]),
        "style": dict(master.get("style") or {}),
        "diff": {
            "summary": clean["summary"],
            "skills": tailored_skills,
            "pinned_bullets": pinned_preview,
            "pinned_indices": clean["pinned_bullets"],
            "experience_order_note": order_note,
        },
    }


def render_cv_preview(tailored_cv: dict[str, Any], language: str = "zh") -> str:
    """Render deterministic Markdown showing the three CV changes for chat review."""
    lang = language_code(language)
    diff = tailored_cv["diff"]
    lines: list[str] = []

    bolded = [it["text"] for grp in diff["skills"] for it in grp["items"] if it["bold"]]
    if lang == "zh":
        lines.append("**二、CV**")
        lines.append("Summary：\n" + diff["summary"])
        if bolded:
            lines.append(f"Skill（已加粗广告点名工具：{', '.join(bolded)}）：")
        else:
            lines.append("Skill（广告没点名工具，所以都不加粗）：")
    else:
        lines.append("**2. CV**")
        lines.append("Summary:\n" + diff["summary"])
        if bolded:
            lines.append(f"Skills (ad-named tools bolded: {', '.join(bolded)}):")
        else:
            lines.append("Skills (no tools named in ad, none bolded):")

    skill_lines: list[str] = []
    for idx, grp in enumerate(diff["skills"], start=1):
        rendered_items = [
            f"**{it['text']}**" if it["bold"] else it["text"]
            for it in grp["items"]
        ]
        skill_lines.append(f"{idx}. {grp['label']}: " + ", ".join(rendered_items) + ".")
    lines.append("\n".join(skill_lines))

    order_note = str(diff.get("experience_order_note") or "").strip()
    if not order_note:
        pinned = diff["pinned_bullets"]
        pinned_indices = diff.get("pinned_indices") or {}
        if not pinned:
            order_note = "保持原顺序不变。" if lang == "zh" else "Keep original order."
        else:
            parts: list[str] = []
            for entry in pinned:
                org = entry.get("organisation") or entry.get("role") or entry.get("entry_id")
                nums = pinned_indices.get(entry["entry_id"], [])
                num_str = ", ".join(str(n) for n in nums)
                if lang == "zh":
                    parts.append(f"{org} 将第 {num_str} 条置顶，其余不变")
                else:
                    parts.append(f"{org} pins bullet(s) {num_str} to top, rest unchanged")
            order_note = ("；".join(parts) + "。") if lang == "zh" else ("; ".join(parts) + ".")

    if lang == "zh":
        lines.append(f"经历顺序：{order_note}")
    else:
        lines.append(f"Experience order: {order_note}")

    return "\n\n".join(lines)


def cv_font_dir() -> Path | None:
    """Folder with Arial.ttf, Arial Bold.ttf, and Arial Italic.ttf, or None.

    JOB_SEEKER_FONT_DIR wins. Otherwise cv_font_dir in Config/Config.yaml.
    """
    env = os.environ.get("JOB_SEEKER_FONT_DIR", "").strip()
    if env:
        return Path(env).expanduser()
    cfg_path = project_root() / "Config" / "Config.yaml"
    if not cfg_path.is_file():
        return None
    try:
        loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(loaded, dict):
        return None
    value = str(loaded.get("cv_font_dir") or "").strip()
    if not value:
        return None
    return Path(value).expanduser()


def _register_cv_fonts(_preferred: str = "Helvetica") -> tuple[str, str, str, str]:
    """Arial when the font folder has all three files; otherwise Helvetica and a plain bullet."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    bullet = "\u2022"
    directory = cv_font_dir()
    if directory is not None:
        regular = directory / "Arial.ttf"
        bold = directory / "Arial Bold.ttf"
        italic = directory / "Arial Italic.ttf"
        if regular.is_file() and bold.is_file() and italic.is_file():
            if "CVArial" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("CVArial", str(regular)))
                pdfmetrics.registerFont(TTFont("CVArialBold", str(bold)))
                pdfmetrics.registerFont(TTFont("CVArialItalic", str(italic)))
            return "CVArial", "CVArialBold", "CVArial", bullet
    return "Helvetica", "Helvetica-Bold", "Helvetica", bullet


def inspect_pdf_style(pdf_path: Path | str) -> dict[str, Any]:
    """Best-effort extraction of basic style hints from an existing Resume.pdf."""
    hints: dict[str, Any] = {
        "preset": "classic_word",
        "font": "Helvetica",
        "margin_left_pt": 90.0,
        "margin_right_pt": 90.0,
        "header_align": "center",
        "heading_case": "as_is",
        "skills_title": "Skills",
        "skills_bullets": True,
        "skills_trailing_period": True,
        "entry_layout": "two_line",
        "justify": True,
        "page_numbers": True,
        "split_entries": True,
    }
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(pdf_path))
        texts = [(page.extract_text() or "") for page in reader.pages]
        joined = "\n".join(texts)
        if re.search(r"^Skill\s*$", joined, re.M):
            hints["skills_title"] = "Skill"
        elif re.search(r"^SKILLS\s*$", joined, re.M):
            hints["skills_title"] = "Skills"
            hints["heading_case"] = "upper"
        if re.search(r"^SUMMARY\s*$", joined, re.M) and re.search(r"^EDUCATION\s*$", joined, re.M):
            hints["heading_case"] = "upper"
        if texts and not re.search(r"(?:^|\n)\s*1\s*$", texts[0]):
            hints["page_numbers"] = False
    except Exception:
        pass
    return hints


def build_cv_pdf(tailored_cv: dict[str, Any], output_path: Path) -> tuple[Path, int]:
    """Generate a clean, unhighlighted A4 CV PDF preserving the classic Word / Render.py layout."""
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise RuntimeError(
            "PDF generation needs reportlab. Install it with: pip install reportlab"
        ) from exc

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    style = dict(tailored_cv.get("style") or {})
    font_r, font_b, bullet_font, bullet_char = _register_cv_fonts(str(style.get("font") or "Helvetica"))

    # Page geometry & rhythm aligned with CV Template/Render.py
    PW, PH = 594.96, 841.92
    LEFT = float(style.get("margin_left_pt", 90.0))
    MARGIN_R = float(style.get("margin_right_pt", 90.0))
    RIGHT = PW - MARGIN_R
    INDENT = LEFT + 14.19
    RULE_X0 = LEFT - 1.44
    RULE_X1 = RIGHT + 1.36
    RULE_DY, RULE_T = 2.64, 0.48
    DATE_RIGHT = RIGHT - 2.34
    TOP_P1, TOP_PN = 85.20, 81.36
    BOTTOM = 770.0
    PAGENUM_X, PAGENUM_Y, PAGENUM_SZ = PW / 2.0 - 3.24, 792.24, 12.0
    BODY, HEAD, NAME = 10.08, 12.0, 13.92

    G_NAME_CONTACT = 12.24
    G_CONTACT_HEAD = 21.12
    G_HEAD_FIRST = 15.36
    G_LINE = 11.52
    G_ROLE_BULLET = 12.72
    G_ENTRY = 14.16
    G_SECTION = 21.24
    GRID = 0.24

    header_align = str(style.get("header_align") or "center").lower()
    heading_case = str(style.get("heading_case") or "as_is").lower()
    skills_bullets = bool(style.get("skills_bullets", True))
    skills_period = bool(style.get("skills_trailing_period", True))
    entry_layout = str(style.get("entry_layout") or "two_line").lower()
    justify_text = bool(style.get("justify", True))
    show_page_nums = bool(style.get("page_numbers", True))
    split_entries = bool(style.get("split_entries", True))
    is_word_preset = str(style.get("preset") or "classic_word").lower() == "classic_word"
    hscale = (10.0 / 10.08) if is_word_preset else 1.0
    compress_min = 0.78 if is_word_preset else 1.0

    def snap(y: float) -> float:
        return round(y / GRID) * GRID

    def sw(txt: str, bold: bool = False, size: float = BODY) -> float:
        return pdfmetrics.stringWidth(txt, font_b if bold else font_r, size) * hscale

    def _tokenize_runs(runs: list[tuple[bool, str]]) -> list[list[tuple[bool, str]]]:
        ws: list[list[tuple[bool, str]]] = []
        cur: list[tuple[bool, str]] = []
        for is_bold, chunk in runs:
            for idx, piece in enumerate(chunk.split(" ")):
                if idx > 0:
                    if cur:
                        ws.append(cur)
                    cur = []
                if piece:
                    cur.append((is_bold, piece))
        if cur:
            ws.append(cur)
        return ws

    def _word_w(word: list[tuple[bool, str]], size: float = BODY) -> float:
        return sum(sw(t, b, size) for b, t in word)

    def _wrap_runs(runs: list[tuple[bool, str]], x0: float, x1: float, size: float = BODY) -> list[list[list[tuple[bool, str]]]]:
        ws = _tokenize_runs(runs)
        lines: list[list[list[tuple[bool, str]]]] = []
        cur: list[list[tuple[bool, str]]] = []
        sp = sw(" ", False, size)
        max_w = x1 - x0
        for w in ws:
            if cur:
                cand = cur + [w]
                glyphs = sum(_word_w(item, size) for item in cand)
                if glyphs + sp * compress_min * (len(cand) - 1) > max_w + 0.01:
                    lines.append(cur)
                    cur = [w]
                    continue
            cur.append(w)
        if cur:
            lines.append(cur)
        return lines or [[]]

    header = tailored_cv["header"]
    c = canvas.Canvas(str(output_path), pagesize=(PW, PH), pageCompression=1)
    c.setTitle(f"CV - {header['name']}")
    c.setAuthor(header["name"])
    page_num = 1

    def draw_text(x: float, y: float, txt: str, *, bold: bool = False, size: float = BODY) -> None:
        if not txt:
            return
        t = c.beginText(x, PH - snap(y))
        t.setFont(font_b if bold else font_r, size)
        if hscale != 1.0:
            t.setHorizScale(hscale * 100.0)
        t.textOut(txt)
        c.drawText(t)

    def draw_bullet_glyph(x: float, y: float) -> None:
        t = c.beginText(x, PH - snap(y))
        t.setFont(bullet_font, BODY)
        t.textOut(bullet_char)
        c.drawText(t)

    def draw_line_words(line: list[list[tuple[bool, str]]], x0: float, y: float, justify: bool, x1: float, size: float = BODY) -> None:
        if not line:
            return
        sp = sw(" ", False, size)
        nat = sum(_word_w(w, size) for w in line) + sp * (len(line) - 1)
        extra = (x1 - x0 - nat) / (len(line) - 1) if (justify and len(line) > 1) else 0.0
        x = x0
        for k, word in enumerate(line):
            for is_bold, chunk in word:
                draw_text(x, y, chunk, bold=is_bold, size=size)
                x += sw(chunk, is_bold, size)
            if k < len(line) - 1:
                draw_text(x, y, " ", bold=False, size=size)
                x += sp + extra

    def draw_paragraph(runs: list[tuple[bool, str]], x0: float, y: float, x1: float, *, justify: bool = True, size: float = BODY) -> float:
        lines = _wrap_runs(runs, x0, x1, size)
        last_y = y
        for idx, ln in enumerate(lines):
            draw_line_words(ln, x0, y, justify and idx < len(lines) - 1, x1, size)
            last_y = y
            y = snap(y + G_LINE)
        return last_y

    def finish_page() -> None:
        if show_page_nums:
            p_str = str(page_num)
            px = (PW - sw(p_str, False, PAGENUM_SZ)) / 2.0
            draw_text(px, PAGENUM_Y, p_str, bold=False, size=PAGENUM_SZ)

    def newpage() -> float:
        nonlocal page_num
        finish_page()
        c.showPage()
        page_num += 1
        return TOP_PN

    def ensure_room(y: float, need: float) -> float:
        if y + need > BOTTOM:
            return newpage()
        return y

    def draw_heading(title: str, y: float) -> None:
        shown = title.upper() if heading_case == "upper" else title
        draw_text(LEFT, y, shown, bold=True, size=HEAD)
        c.rect(RULE_X0, PH - snap(y + RULE_DY) - RULE_T, RULE_X1 - RULE_X0, RULE_T, stroke=0, fill=1)

    def entry_height(entry: dict[str, Any], first_only: bool = False) -> float:
        bullets = entry.get("bullets") or []
        if entry_layout == "inline":
            head_parts = [entry["role"]]
            if entry.get("organisation"):
                head_parts.append(f"— {entry['organisation']}")
            meta = [p for p in (entry.get("location", ""), entry.get("dates", "")) if p]
            if meta:
                head_parts.append("| " + " | ".join(meta))
            h = G_LINE * max(1, len(_wrap_runs([(True, " ".join(head_parts))], LEFT, RIGHT)))
        else:
            has_both = bool(entry.get("organisation")) and bool(entry.get("role"))
            h = G_LINE if has_both else 0.0
        subset = bullets[:1] if first_only else bullets
        for idx, b in enumerate(subset):
            b_lines = max(1, len(_wrap_runs([(False, b)], INDENT, RIGHT)))
            h += (G_ROLE_BULLET if idx == 0 else G_LINE) + G_LINE * (b_lines - 1)
        return h

    # 1. Header
    y = TOP_P1
    nm = header["name"]
    nx = (PW - sw(nm, True, NAME)) / 2.0 if header_align == "center" else LEFT
    draw_text(nx, y, nm, bold=True, size=NAME)
    y = snap(y + G_NAME_CONTACT)
    contact_parts = [
        p
        for p in [
            header.get("location", ""),
            header.get("phone", ""),
            header.get("email", ""),
            *header.get("links", []),
        ]
        if p
    ]
    if contact_parts:
        ct = " | ".join(contact_parts)
        cx = (PW - sw(ct, False, BODY)) / 2.0 if header_align == "center" else LEFT
        draw_text(cx, y, ct, bold=False, size=BODY)
    y = snap(y + G_CONTACT_HEAD)

    # 2. Summary
    draw_heading("Summary", y)
    last_y = draw_paragraph([(False, tailored_cv["summary"])], LEFT, snap(y + G_HEAD_FIRST), RIGHT, justify=justify_text)

    # 3. Skills (always directly below Summary)
    skill_runs_list: list[list[tuple[bool, str]]] = []
    for grp in tailored_cv["skills"]:
        runs: list[tuple[bool, str]] = [(False, f"{grp['label']}: ")]
        for idx, it in enumerate(grp["items"]):
            if idx > 0:
                runs.append((False, ", "))
            runs.append((bool(it.get("bold")), str(it["text"])))
        if skills_period:
            runs.append((False, "."))
        skill_runs_list.append(runs)

    sk_x0 = INDENT if skills_bullets else LEFT
    sk_lines_count = sum(max(1, len(_wrap_runs(r, sk_x0, RIGHT))) for r in skill_runs_list)
    y = ensure_room(snap(last_y + G_SECTION), G_HEAD_FIRST + G_LINE * max(0, sk_lines_count - 1))
    draw_heading(str(tailored_cv.get("skills_title") or "Skills"), y)
    y = snap(y + G_HEAD_FIRST)
    for idx, runs in enumerate(skill_runs_list):
        if idx > 0:
            y = snap(last_y + G_LINE)
        if skills_bullets:
            draw_bullet_glyph(LEFT, y)
        last_y = draw_paragraph(runs, sk_x0, y, RIGHT, justify=justify_text)

    # 4. Remaining sections in exact master order
    for sec in tailored_cv["sections"]:
        entries = sec.get("entries") or []
        plain_sec_text = str(sec.get("text") or "").strip()
        # Also treat single-entry Reference section with no org/dates/bullets as plain unbolded text
        if (
            not plain_sec_text
            and sec["title"].strip().lower() in {"reference", "references"}
            and len(entries) == 1
            and not entries[0].get("organisation")
            and not entries[0].get("dates")
            and not entries[0].get("bullets")
        ):
            plain_sec_text = entries[0]["role"]

        if plain_sec_text:
            y = ensure_room(snap(last_y + G_SECTION), G_HEAD_FIRST + G_LINE)
            draw_heading(sec["title"], y)
            last_y = draw_paragraph([(False, plain_sec_text)], LEFT, snap(y + G_HEAD_FIRST), RIGHT, justify=justify_text)
            continue

        if not entries:
            continue
        y = ensure_room(snap(last_y + G_SECTION), G_HEAD_FIRST + entry_height(entries[0], first_only=split_entries))
        draw_heading(sec["title"], y)
        y = snap(y + G_HEAD_FIRST)

        for k, entry in enumerate(entries):
            if k > 0:
                y = ensure_room(snap(last_y + G_ENTRY), entry_height(entry, first_only=split_entries))
            if entry_layout == "inline":
                runs_head: list[tuple[bool, str]] = [(True, entry["role"])]
                if entry.get("organisation"):
                    runs_head.append((False, f" — {entry['organisation']}"))
                meta = [p for p in (entry.get("location", ""), entry.get("dates", "")) if p]
                if meta:
                    runs_head.append((False, " | " + " | ".join(meta)))
                last_y = draw_paragraph(runs_head, LEFT, y, RIGHT, justify=False)
                y = last_y
            else:
                if entry.get("organisation"):
                    draw_text(LEFT, y, entry["organisation"], bold=True, size=BODY)
                    y = snap(y + G_LINE)
                    draw_text(LEFT, y, entry["role"], bold=False, size=BODY)
                else:
                    draw_text(LEFT, y, entry["role"], bold=True, size=BODY)
                dt = entry.get("dates") or ""
                if dt:
                    draw_text(DATE_RIGHT - sw(dt, False, BODY), y, dt, bold=False, size=BODY)
                last_y = y

            bullets = entry.get("bullets") or []
            for b_idx, b_text in enumerate(bullets):
                b_lines = max(1, len(_wrap_runs([(False, b_text)], INDENT, RIGHT)))
                y = snap(last_y + (G_ROLE_BULLET if b_idx == 0 else G_LINE))
                if split_entries and b_idx > 0 and y + G_LINE * (b_lines - 1) > BOTTOM:
                    y = newpage()
                draw_bullet_glyph(LEFT, y)
                last_y = draw_paragraph([(False, b_text)], INDENT, y, RIGHT, justify=justify_text)

    finish_page()
    c.save()
    pages = pdf_page_count(output_path)
    return output_path, pages


def check_cv(
    tailored_cv: dict[str, Any],
    *,
    banned_names: list[str] | None = None,
    pdf_path: Path | None = None,
    max_pages: int | None = None,
) -> CVCheckResult:
    """Run deterministic post-generation checks on the tailored CV and PDF."""
    errors: list[str] = []
    warnings: list[str] = []
    limit = max_pages or int(tailored_cv.get("layout", {}).get("max_pages", DEFAULT_MAX_PAGES))

    all_text_parts = [tailored_cv["summary"]]
    for grp in tailored_cv["skills"]:
        all_text_parts.append(grp["label"])
        all_text_parts.extend(it["text"] for it in grp["items"])
    for sec in tailored_cv["sections"]:
        for entry in sec["entries"]:
            all_text_parts.extend(entry["bullets"])
    joined = "\n".join(all_text_parts)

    placeholders = sorted(set(PLACEHOLDER_RE.findall(joined)))
    if placeholders:
        errors.append(f"Unreplaced placeholders in CV: {', '.join(placeholders)}")

    if banned_names:
        summary_no_parens = _PAREN_RE.sub("", tailored_cv["summary"])
        for banned in banned_names:
            b = str(banned or "").strip()
            if b and re.search(rf"\b{re.escape(b)}\b", summary_no_parens, re.I):
                errors.append(f"CV summary body contains banned name: {b}")

    pages: int | None = None
    if pdf_path is not None:
        pages = pdf_page_count(pdf_path)
        if pages > limit:
            errors.append(f"CV PDF is {pages} pages; maximum allowed is {limit} pages")

    return CVCheckResult(
        ok=not errors,
        errors=errors,
        warnings=warnings,
        page_count=pages,
        max_pages=limit,
    )
