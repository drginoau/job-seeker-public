"""Match a job title against the user's target_roles."""

from __future__ import annotations

import re
from unicodedata import normalize

SENIORITY = frozenset(
    {
        "graduate",
        "grad",
        "junior",
        "mid",
        "middle",
        "senior",
        "lead",
        "principal",
        "intern",
        "internship",
        "assistant",
        "entry",
        "cadet",
        "trainee",
        "manager",
        "director",
        "head",
        "chief",
        "vp",
        "associate",
        "apprentice",
        "level",
    }
)

STOP = frozenset({"and", "or", "the", "of", "for", "a", "an", "to", "in", "on", "at", "&"})

# Light stems so "engineer"/"engineering" and "building"/"build" line up.
_STEM_SUFFIXES = ("ings", "ing", "ers", "er", "ants", "ant", "ions", "ion", "ies", "s")


def normalize_title(title: str) -> str:
    text = normalize("NFKC", title or "").lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def stem(token: str) -> str:
    if len(token) <= 4:
        return token
    for suffix in _STEM_SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            return token[: -len(suffix)]
    return token


def tokens(title: str) -> set[str]:
    return {stem(part) for part in normalize_title(title).split() if part}


def split_seniority(title: str) -> tuple[set[str], set[str]]:
    all_tokens = tokens(title)
    seniority = {part for part in all_tokens if part in SENIORITY or stem(part) in SENIORITY}
    topics = {part for part in all_tokens if part not in SENIORITY and part not in STOP}
    return seniority, topics


def match_target_roles(job_title: str, target_roles: list[str]) -> tuple[str, str]:
    """Return ("match" | "partial" | "mismatch", reason).

    A shared discipline word (Engineer, Bridge, Building, Accountant, …) is
    enough to stay for discussion. No shared topic tokens means a hard no.
    """
    roles = [role.strip() for role in target_roles if str(role).strip()]
    if not roles or not (job_title or "").strip():
        return "match", ""

    job_seniority, job_topics = split_seniority(job_title)
    if not job_topics:
        return "partial", (
            f"Title {job_title!r} is too generic to match the target roles "
            f"({', '.join(roles)})."
        )

    best = "mismatch"
    for role in roles:
        _sen, topics = split_seniority(role)
        if not topics:
            continue
        shared = job_topics & topics
        if not shared:
            continue
        same_discipline = job_topics == topics or job_topics <= topics or topics <= job_topics
        if same_discipline and job_seniority == _sen:
            return "match", ""
        best = "partial"

    if best == "partial":
        return (
            "partial",
            f"Title {job_title!r} is only partly related to the target roles "
            f"({', '.join(roles)}).",
        )
    return (
        "mismatch",
        f"Title {job_title!r} does not match any target role ({', '.join(roles)}).",
    )
