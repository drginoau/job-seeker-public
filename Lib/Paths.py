"""Locate the product root and the fixed data / profile files. pathlib only."""

from __future__ import annotations

import os
import re
from pathlib import Path

from Lib.Textutil import short_company_name

_ACRONYMS = {
    "cv": "CV",
    "qa": "QA",
    "pdf": "PDF",
    "mcp": "MCP",
    "gcp": "GCP",
    "api": "API",
    "jd": "JD",
    "linkedin": "LinkedIn",
    "cn": "CN",
    "en": "EN",
}

# Product-root markers. Matching ignores case, hyphens, and underscores so an
# older tree is recognised and then renamed to these spellings.
_MARKERS = ("Skills", "Config", "README.md")


def _fold_key(name: str) -> str:
    """Identity used to recognise an older spelling of the same path."""
    return " ".join(re.sub(r"[-_]+", " ", name).casefold().split())


def _rename_to(existing: Path, target: Path) -> Path:
    """Rename existing to target, including on case-insensitive disks."""
    if existing.name == target.name:
        return existing
    parent = target.parent
    tmp = parent / f".__rename__{target.name}"
    index = 0
    while tmp.exists():
        index += 1
        tmp = parent / f".__rename{index}__{target.name}"
    existing.rename(tmp)
    if target.exists() and target.resolve() != tmp.resolve():
        tmp.rename(existing)
        return target
    tmp.rename(target)
    return target


def _normalize_child(parent: Path, desired: str, *, want_dir: bool) -> Path:
    """Return parent/desired, adopting any older spelling instead of creating a second entry."""
    target = parent / desired
    if not parent.is_dir():
        return target
    folded = _fold_key(desired)
    matches: list[Path] = []
    for child in parent.iterdir():
        if child.name.startswith("."):
            continue
        if want_dir and not child.is_dir():
            continue
        if not want_dir and not child.is_file():
            continue
        if _fold_key(child.name) == folded:
            matches.append(child)
    exact = [child for child in matches if child.name == desired]
    if exact:
        return exact[0]
    if not matches:
        return target
    return _rename_to(matches[0], target)


def _has_named(parent: Path, desired: str) -> bool:
    if (parent / desired).exists():
        return True
    if not parent.is_dir():
        return False
    folded = _fold_key(desired)
    return any(_fold_key(child.name) == folded for child in parent.iterdir())


def _dir(parent: Path, name: str) -> Path:
    if parent.is_dir():
        return _normalize_child(parent, name, want_dir=True)
    return parent / name


def _file(parent: Path, name: str) -> Path:
    if parent.is_dir():
        return _normalize_child(parent, name, want_dir=False)
    return parent / name


def project_root(start: Path | None = None) -> Path:
    """Walk upward from start (or this file) until the product root is found."""
    env_root = os.environ.get("JOB_SEEKER_ROOT", "").strip()
    if env_root:
        return Path(env_root).resolve()
    here = Path(start).resolve() if start is not None else Path(__file__).resolve()
    if here.is_file():
        here = here.parent
    for candidate in [here, *here.parents]:
        if all(_has_named(candidate, marker) for marker in _MARKERS):
            return candidate
    raise FileNotFoundError(f"Cannot find the job seeker root from {here}")


def data_dir(root: Path | None = None) -> Path:
    base = root or project_root()
    return _dir(base, "Data") if base.is_dir() else base / "Data"


def profile_dir(root: Path | None = None) -> Path:
    base = root or project_root()
    return _dir(base, "Profile") if base.is_dir() else base / "Profile"


def config_dir(root: Path | None = None) -> Path:
    base = root or project_root()
    return _dir(base, "Config") if base.is_dir() else base / "Config"


def config_path(root: Path | None = None) -> Path:
    return _file(config_dir(root), "Config.yaml")


def tracker_path(root: Path | None = None) -> Path:
    return _file(data_dir(root), "Tracker.xlsx")


def pending_path(root: Path | None = None) -> Path:
    return _file(data_dir(root), "Pending.md")


def memory_dir(root: Path | None = None) -> Path:
    return _dir(data_dir(root), "Memory")


def memory_path(root: Path | None = None) -> Path:
    return _file(memory_dir(root), "QA.md")


def memory_file(root: Path | None, name: str) -> Path:
    return _file(memory_dir(root), name)


def profile_file(root: Path | None, name: str) -> Path:
    return _file(profile_dir(root), name)


def scan_cursor_path(root: Path | None = None) -> Path:
    return _file(data_dir(root), "Scan Cursor.json")


def jobs_dir(root: Path | None = None) -> Path:
    return _dir(data_dir(root), "Jobs")


def raw_dir(root: Path | None = None, day: str | None = None) -> Path:
    base = _dir(jobs_dir(root), "Raw")
    return base / day if day else base


def logs_dir(root: Path | None = None) -> Path:
    return _dir(data_dir(root), "Logs")


def backups_dir(root: Path | None = None) -> Path:
    return _dir(data_dir(root), "Backups")


def _canonical_label(text: str) -> str:
    raw = " ".join(re.sub(r"[-_]+", " ", str(text or "").strip()).split())
    words: list[str] = []
    for word in raw.split(" "):
        low = word.casefold()
        if low in _ACRONYMS:
            words.append(_ACRONYMS[low])
        elif word:
            words.append(word[:1].upper() + word[1:])
    return " ".join(words)


def _company_for_name(company: str) -> str:
    return " ".join(short_company_name(company).split())


def _job_dir_name(job_no: str, company: str) -> str:
    short = _company_for_name(company)
    no = " ".join(str(job_no or "").split())
    if no and short:
        return f"{no} {short}"
    return no or short


def _normalize_document_filenames(folder: Path) -> None:
    """Rewrite '<type> - <rest>' so the type uses the canonical spelling."""
    if not folder.is_dir():
        return
    for child in list(folder.iterdir()):
        if not child.is_file() or " - " not in child.name:
            continue
        kind, sep, rest = child.name.partition(" - ")
        new_name = f"{_canonical_label(kind)}{sep}{rest}"
        if new_name != child.name:
            _rename_to(child, child.with_name(new_name))


def cover_letter_dir(root: Path | None = None) -> Path:
    return _dir(data_dir(root), "Cover Letter")


def job_folder(root: Path, job_no: str, company: str) -> Path:
    """Return Data/Cover Letter/<No> <Short Company>/."""
    parent = cover_letter_dir(root)
    name = _job_dir_name(job_no, company)
    folder = _dir(parent, name) if parent.is_dir() else parent / name
    if folder.is_dir():
        _normalize_document_filenames(folder)
        for kind, suffix in (
            ("Cover Letter", "pdf"),
            ("Cover Letter", "txt"),
            ("Cover Letter", "check.json"),
            ("CV", "pdf"),
            ("CV", "check.json"),
            ("Application Email", "md"),
        ):
            _file(folder, document_filename(kind, company, suffix))
    return folder


def outreach_dir(root: Path | None = None) -> Path:
    return _dir(data_dir(root), "Outreach")


def outreach_folder(root: Path, job_no: str, company: str) -> Path:
    """Return Data/Outreach/<No> <Short Company>/."""
    parent = outreach_dir(root)
    name = _job_dir_name(job_no, company)
    folder = _dir(parent, name) if parent.is_dir() else parent / name
    if folder.is_dir():
        _normalize_document_filenames(folder)
    return folder


def document_filename(doc_type: str, company: str, suffix: str) -> str:
    """Return '<Type> - <Short Company>.<suffix>' with spaces and canonical capitals."""
    short = _company_for_name(company)
    kind = _canonical_label(doc_type)
    stem = f"{kind} - {short}" if kind and short else (kind or short)
    ext = str(suffix).lstrip(".")
    return f"{stem}.{ext}" if ext else stem


def adopt_filename(folder: Path, name: str) -> Path:
    """Return folder/name, renaming an older spelling of that file when one is present."""
    return _file(folder, name)


# Skill folders. Resolve with pathlib only — works on Mac and Windows.
SKILL_FOLDERS = {
    "manager": "1 Manager",
    "radar": "2 Radar",
    "writer": "3 Writer",
    "apply": "4 Apply",
    "outreach": "5 Outreach",
}


def skill_dir(name: str, root: Path | None = None) -> Path:
    """Return Skills/<folder> for a short name (manager, radar, writer, apply, outreach)."""
    base = root or project_root()
    skills = _dir(base, "Skills") if base.is_dir() else base / "Skills"
    folder = SKILL_FOLDERS.get(name, name)
    return _dir(skills, folder) if skills.is_dir() else skills / folder


def skill_script(name: str, script: str, root: Path | None = None) -> Path:
    folder = skill_dir(name, root)
    scripts = _dir(folder, "Scripts") if folder.is_dir() else folder / "Scripts"
    return _file(scripts, script) if scripts.is_dir() else scripts / script
