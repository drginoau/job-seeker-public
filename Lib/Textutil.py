"""Plain-text helpers: width, normalisation, job ids from URLs."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import parse_qs, urlparse

_COMPANY_SUFFIXES = (
    "pty ltd",
    "pty. ltd.",
    "pty limited",
    "proprietary limited",
    "limited",
    "ltd",
    "inc",
    "incorporated",
    "llc",
    "llp",
    "plc",
    "co",
    "company",
    "group",
    "holdings",
    "australia",
    "au",
)

_JOB_ID_PATTERNS = (
    re.compile(r"seek\.[^/]+/job/(\d+)", re.I),
    re.compile(r"linkedin\.com/jobs/view/(\d+)", re.I),
    re.compile(r"[?&]currentJobId=(\d+)", re.I),
    re.compile(r"[?&]jk=([0-9a-f]+)", re.I),
    re.compile(r"indeed\.[^/]+/viewjob[^/]*", re.I),
)


def display_width(text: str) -> int:
    """Column width units: CJK / fullwidth = 2, everything else = 1."""
    width = 0
    for char in str(text):
        if unicodedata.east_asian_width(char) in {"W", "F"}:
            width += 2
        else:
            width += 1
    return width


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def normalize_company(name: str) -> str:
    text = unicodedata.normalize("NFKC", name or "").lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text)
    text = normalize_space(text)
    changed = True
    while changed and text:
        changed = False
        for suffix in _COMPANY_SUFFIXES:
            if text == suffix:
                break
            if text.endswith(" " + suffix):
                text = text[: -len(suffix) - 1].strip()
                changed = True
                break
    return text


def normalize_title(title: str) -> str:
    text = unicodedata.normalize("NFKC", title or "").lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text)
    return normalize_space(text)


def job_key(company: str, title: str) -> str:
    return f"{normalize_company(company)}|{normalize_title(title)}"


def job_id_from_url(url: str) -> str:
    if not url:
        return ""
    for pattern in _JOB_ID_PATTERNS:
        match = pattern.search(url)
        if match and match.groups():
            return match.group(1)
        if match and "indeed" in pattern.pattern and "jk=" not in pattern.pattern:
            parsed = urlparse(url)
            values = parse_qs(parsed.query).get("jk") or parse_qs(parsed.query).get("vjk")
            if values:
                return values[0]
    parsed = urlparse(url)
    values = parse_qs(parsed.query)
    for key in ("jk", "vjk", "jobId", "jobid", "currentJobId"):
        if values.get(key):
            return values[key][0]
    tail = parsed.path.rstrip("/").split("/")[-1]
    if tail.isdigit() or re.fullmatch(r"[0-9a-f]{8,}", tail):
        return tail
    return ""


def platform_from_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "seek." in host:
        return "SEEK"
    if "linkedin." in host:
        return "LinkedIn"
    if "indeed." in host:
        return "Indeed"
    return ""


def canonical_job_url(url: str) -> str:
    """Strip tracking params but keep job-id query keys (Indeed jk=, etc.)."""
    if not url:
        return ""
    parsed = urlparse(url.replace("&amp;", "&").strip())
    qs = parse_qs(parsed.query)
    kept: list[str] = []
    for key in ("jk", "vjk", "currentJobId", "jobId", "jobid"):
        if qs.get(key):
            kept.append(f"{key}={qs[key][0]}")
    base = f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}".lower()
    return base + (("?" + "&".join(kept)) if kept else "")


# Display names: strip legal suffixes, but keep words such as Group.
_LEGAL_SUFFIXES = (
    "proprietary limited",
    "pty. limited",
    "pty limited",
    "pty. ltd.",
    "pty. ltd",
    "pty ltd.",
    "pty ltd",
    "limited",
    "ltd.",
    "ltd",
    "inc.",
    "inc",
)

_ABBREVIATIONS = (
    "e.g.",
    "i.e.",
    "etc.",
    "mr.",
    "mrs.",
    "ms.",
    "dr.",
    "ltd.",
    "inc.",
    "pty.",
)


def short_company_name(name: str) -> str:
    """Strip legal suffixes for folder and file names. 'Group' is kept."""
    text = " ".join((name or "").split())
    changed = True
    while changed and text:
        changed = False
        lowered = text.lower()
        for suffix in _LEGAL_SUFFIXES:
            token = " " + suffix
            if lowered.endswith(token):
                text = text[: len(text) - len(suffix)].rstrip(" ,.")
                text = " ".join(text.split())
                changed = True
                break
            if lowered == suffix:
                return ""
    return text


def split_sentences(text: str) -> list[str]:
    """Split a bullet into sentences. Common abbreviations are not treated as ends."""
    raw = " ".join((text or "").split())
    if not raw:
        return []
    protected = raw
    for abbr in _ABBREVIATIONS:
        protected = re.sub(re.escape(abbr), abbr.replace(".", "\0"), protected, flags=re.I)
    parts = re.split(r"(?<=[.!?])\s+", protected)
    return [part.replace("\0", ".").strip() for part in parts if part.strip()]


def sentence_count(text: str) -> int:
    return len(split_sentences(text))


def contains_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))
