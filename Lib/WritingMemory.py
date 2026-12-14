"""Writing memory bank for 3 Writer: reusable approved skill bullets, summaries, and preferences."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from Lib.Paths import memory_file


def writing_bank_path(root: Path) -> Path:
    return memory_file(root, "Writing Bank.json")


def preferences_path(root: Path) -> Path:
    return memory_file(root, "Preferences.md")


def _norm_key(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9\u4e00-\u9fff]+", (text or "").lower()))


def load_bank(root: Path) -> dict[str, Any]:
    path = writing_bank_path(root)
    if not path.is_file():
        return {"skills": [], "strongest": [], "cv_summaries": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"skills": [], "strongest": [], "cv_summaries": []}
    return {
        "skills": list(data.get("skills") or []),
        "strongest": list(data.get("strongest") or []),
        "cv_summaries": list(data.get("cv_summaries") or []),
    }


def save_bank(root: Path, bank: dict[str, Any]) -> Path:
    path = writing_bank_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _upsert_named_item(items: list[dict[str, Any]], entry: dict[str, Any]) -> list[dict[str, Any]]:
    key = _norm_key(entry.get("name", ""))
    if not key:
        return items
    updated: list[dict[str, Any]] = []
    replaced = False
    for existing in items:
        if _norm_key(existing.get("name", "")) == key:
            updated.append(entry)
            replaced = True
        else:
            updated.append(existing)
    if not replaced:
        updated.append(entry)
    return updated


def record_approved_outline(
    root: Path,
    outline: dict[str, Any],
    *,
    job_no: str = "",
    company: str = "",
    approved_date: str = "",
) -> Path:
    """Save approved Cover Letter skills, strongest skill, and CV summary into Writing Bank.json."""
    bank = load_bank(root)
    day = approved_date or date.today().isoformat()
    jno = str(job_no or outline.get("job_no") or "").strip()
    comp = str(company or outline.get("company") or "").strip()
    job_title = str(outline.get("job_title") or "").strip()
    source = f"{jno} {comp}".strip() or comp or "approved"

    for skill in outline.get("skills") or []:
        if not isinstance(skill, dict):
            continue
        name = str(skill.get("name") or "").strip()
        bullet = str(skill.get("bullet") or "").strip()
        if name and bullet:
            bank["skills"] = _upsert_named_item(
                bank["skills"],
                {
                    "name": name,
                    "bullet": bullet,
                    "job_title": job_title,
                    "source": source,
                    "date": day,
                },
            )

    strongest = outline.get("strongest")
    if isinstance(strongest, dict):
        name = str(strongest.get("name") or "").strip()
        bullet = str(strongest.get("bullet") or "").strip()
        if name and bullet:
            bank["strongest"] = _upsert_named_item(
                bank["strongest"],
                {
                    "name": name,
                    "bullet": bullet,
                    "job_title": job_title,
                    "source": source,
                    "date": day,
                },
            )

    cv_block = outline.get("cv")
    if isinstance(cv_block, dict):
        summary = str(cv_block.get("summary") or "").strip()
        if summary:
            summaries = [s for s in bank["cv_summaries"] if s.get("source") != source]
            summaries.append(
                {
                    "summary": summary,
                    "job_title": job_title,
                    "source": source,
                    "date": day,
                }
            )
            # Keep most recent 20 summaries
            bank["cv_summaries"] = summaries[-20:]

    return save_bank(root, bank)


def lookup_bank(root: Path, query: str = "") -> dict[str, Any]:
    """Return matching skills, strongest skills, and CV summaries (or all if query is empty)."""
    bank = load_bank(root)
    q = (query or "").strip().lower()
    if not q:
        return bank
    tokens = [t for t in re.findall(r"[a-z0-9\u4e00-\u9fff]+", q) if len(t) >= 2]

    def _matches(text: str) -> bool:
        hay = (text or "").lower()
        if q in hay:
            return True
        return bool(tokens) and any(tok in hay for tok in tokens)

    return {
        "skills": [
            s for s in bank["skills"] if _matches(f"{s.get('name', '')} {s.get('bullet', '')} {s.get('job_title', '')}")
        ],
        "strongest": [
            s
            for s in bank["strongest"]
            if _matches(f"{s.get('name', '')} {s.get('bullet', '')} {s.get('job_title', '')}")
        ],
        "cv_summaries": [
            s for s in bank["cv_summaries"] if _matches(f"{s.get('job_title', '')} {s.get('summary', '')}")
        ],
    }


def add_preference(
    root: Path,
    rule: str,
    *,
    source: str = "",
    recorded_date: str = "",
) -> Path:
    """Append a standing user writing/search preference to Data/Memory/Preferences.md."""
    clean_rule = " ".join((rule or "").split()).strip()
    if not clean_rule:
        raise ValueError("Preference rule cannot be empty")
    path = preferences_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    day = recorded_date or date.today().isoformat()
    src = source.strip() or "chat"
    entry = f"- {clean_rule} (set {day}; source: {src})"

    if path.is_file():
        text = path.read_text(encoding="utf-8")
    else:
        text = "# Preference memory\n\n"

    if clean_rule.lower() in text.lower():
        return path

    text = text.replace("(No records yet)", "").rstrip()
    updated = text + "\n" + entry + "\n"
    path.write_text(updated, encoding="utf-8")
    return path
