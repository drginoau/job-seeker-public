"""Turn Profile/Job Filters.md into keyword rules the radar can apply in code."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# Strong signals that a role requires PR or citizenship.
PR_PATTERNS = (
    re.compile(r"\baustralian citizens?(?:\s+only)?\b", re.I),
    re.compile(r"\bmust be (?:an )?australian citizen\b", re.I),
    re.compile(r"\bcitizenship (?:is )?required\b", re.I),
    re.compile(r"\bpermanent residents?(?:\s+only)?\b", re.I),
    re.compile(r"\bmust (?:have|hold) (?:a |an )?(?:pr|permanent residency)\b", re.I),
    re.compile(r"\b(?:pr|permanent residency) (?:is )?required\b", re.I),
    re.compile(r"\bcitizen(?:ship)? or pr\b", re.I),
    re.compile(r"\bpr or citizen(?:ship)?\b", re.I),
    re.compile(r"要求\s*(?:pr|公民|永久居民)", re.I),
    re.compile(r"仅限\s*(?:公民|pr|永久居民)", re.I),
)

# Do not treat visa-friendly wording as a hard no.
PR_SAFE_PATTERNS = (
    re.compile(r"visa holders? welcome", re.I),
    re.compile(r"work(?:ing)? (?:rights|visa) (?:are )?(?:required|needed)", re.I),
    re.compile(r"must have (?:full )?work(?:ing)? rights", re.I),
)

UNIVERSITY_PATTERNS = (
    re.compile(r"\buniversit(?:y|ies)\b", re.I),
    re.compile(r"\bhigher education\b", re.I),
    re.compile(r"\bacademia\b", re.I),
    re.compile(r"\blecturer\b", re.I),
    re.compile(r"\bprofessor\b", re.I),
    re.compile(r"大学", re.I),
    re.compile(r"高校", re.I),
)

# Strong on-site / construction-site wording. Weaker hits are left for the AI.
SITE_STRONG_PATTERNS = (
    re.compile(r"\bsite[- ]based\b", re.I),
    re.compile(r"\bon[- ]site (?:role|position|work|based)\b", re.I),
    re.compile(r"\bfull[- ]time on[- ]site\b", re.I),
    re.compile(r"\bconstruction site\b", re.I),
    re.compile(r"\bregular(?:ly)? (?:attend|visit|work)(?:ing)? (?:the |on )?site\b", re.I),
    re.compile(r"经常去工地", re.I),
    re.compile(r"驻场", re.I),
    re.compile(r"工地(?:岗位|为主|工作)", re.I),
)

SITE_WEAK_PATTERNS = (
    re.compile(r"\bon[- ]site\b", re.I),
    re.compile(r"\bsite work\b", re.I),
    re.compile(r"\bsite visits?\b", re.I),
    re.compile(r"\b工地\b", re.I),
)

# Common AU city names used when the user named a target city.
KNOWN_CITIES = {
    "melbourne": {"melbourne", "melb", "墨尔本"},
    "sydney": {"sydney", "悉尼"},
    "brisbane": {"brisbane", "布里斯班"},
    "perth": {"perth", "珀斯"},
    "adelaide": {"adelaide", "阿德莱德"},
    "canberra": {"canberra", "堪培拉"},
    "hobart": {"hobart", "霍巴特"},
    "darwin": {"darwin", "达尔文"},
    "gold coast": {"gold coast", "黄金海岸"},
    "newcastle": {"newcastle"},
    "geelong": {"geelong", "吉朗"},
    "wollongong": {"wollongong"},
    "auckland": {"auckland", "奥克兰"},
    "wellington": {"wellington"},
}


@dataclass
class FilterRules:
    target_locations: list[str] = field(default_factory=list)
    reject_pr_required: bool = False
    reject_university: bool = False
    reject_site_work: bool = False
    extra_reject_keywords: list[str] = field(default_factory=list)
    raw_reject_bullets: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "target_locations": list(self.target_locations),
            "reject_pr_required": self.reject_pr_required,
            "reject_university": self.reject_university,
            "reject_site_work": self.reject_site_work,
            "extra_reject_keywords": list(self.extra_reject_keywords),
            "raw_reject_bullets": list(self.raw_reject_bullets),
        }


def parse_job_filters(path: Path) -> FilterRules:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    bullets = _user_rule_bullets(text)
    rules = FilterRules(raw_reject_bullets=list(bullets))
    leftover: list[str] = []
    for bullet in bullets:
        lower = bullet.lower()
        if _looks_like_location(lower):
            rules.target_locations.extend(_extract_locations(bullet))
            continue
        if _looks_like_pr_rule(lower):
            rules.reject_pr_required = True
            continue
        if _looks_like_university(lower):
            rules.reject_university = True
            continue
        if _looks_like_site(lower):
            rules.reject_site_work = True
            continue
        leftover.append(bullet)
    rules.extra_reject_keywords = leftover
    # Deduplicate locations, keep order.
    seen: set[str] = set()
    unique: list[str] = []
    for item in rules.target_locations:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    rules.target_locations = unique
    return rules


def _user_rule_bullets(text: str) -> list[str]:
    """Read bullets under '用户规则' inside the hard-reject section only."""
    lines = text.splitlines()
    bullets: list[str] = []
    in_hard_section = False
    in_block = False
    for line in lines:
        hashes = len(line) - len(line.lstrip("#"))
        heading = line.strip().lstrip("#").strip().lower()
        if hashes == 2:
            in_hard_section = any(
                key in heading
                for key in ("直接拒", "hard-no", "hard no", "hard reject", "reject rules")
            )
            in_block = False
            continue
        if hashes >= 1 and heading in {"用户规则", "user rules", "user rule"}:
            in_block = in_hard_section
            continue
        if in_block and hashes >= 1:
            in_block = False
            continue
        if in_block:
            stripped = line.strip()
            if stripped.startswith(("-", "*")):
                item = stripped.lstrip("-* ").strip()
                if item and "尚未填写" not in item and "not yet" not in item.lower():
                    bullets.append(item)
    return bullets


def _looks_like_location(lower: str) -> bool:
    return any(key in lower for key in ("工作地点", "地点", "城市", "city", "location", "region", "地区"))


def _looks_like_pr_rule(lower: str) -> bool:
    return any(key in lower for key in ("pr", "公民", "citizen", "工作权限", "签证", "visa", "permanent resident"))


def _looks_like_university(lower: str) -> bool:
    return any(key in lower for key in ("大学", "university", "universities", "高校", "academia"))


def _looks_like_site(lower: str) -> bool:
    return any(key in lower for key in ("工地", "site-based", "site based", "on-site", "on site", "驻场"))


def _extract_locations(bullet: str) -> list[str]:
    after = bullet
    for sep in ("：", ":"):
        if sep in bullet:
            after = bullet.split(sep, 1)[1]
            break
    parts = re.split(r"[,/，、;；]| and ", after)
    found: list[str] = []
    for part in parts:
        token = part.strip()
        if not token:
            continue
        # Drop leading verbs / labels leftovers.
        token = re.sub(r"^(只要|仅限|only|in)\s+", "", token, flags=re.I).strip()
        if token:
            found.append(token)
    return found


def haystack(job: dict) -> str:
    parts = [
        job.get("title") or "",
        job.get("company") or "",
        job.get("location") or "",
        job.get("snippet") or "",
        job.get("description") or "",
    ]
    return "\n".join(parts)


def location_mismatch(location: str, targets: list[str]) -> bool:
    """True when the job is clearly in a different known city than every target."""
    if not targets or not location:
        return False
    loc = location.lower()
    target_keys: set[str] = set()
    for target in targets:
        t = target.lower().strip()
        target_keys.add(t)
        for canonical, aliases in KNOWN_CITIES.items():
            if t == canonical or t in aliases:
                target_keys.add(canonical)
                target_keys.update(aliases)
    # If the location itself mentions a target, it matches.
    if any(key in loc for key in target_keys if key):
        return False
    # Remote / nationwide / missing city: not a hard mismatch.
    if re.search(r"\b(remote|australia|nationwide|various|multiple)\b", loc, re.I):
        return False
    other_cities: set[str] = set()
    for canonical, aliases in KNOWN_CITIES.items():
        if canonical in target_keys or aliases & target_keys:
            continue
        other_cities.add(canonical)
        other_cities.update(aliases)
    return any(re.search(rf"\b{re.escape(city)}\b", loc, re.I) for city in other_cities if city)


def classify_against_rules(
    job: dict,
    rules: FilterRules,
    target_roles: list[str] | None = None,
) -> tuple[str | None, str | None, bool]:
    """Return (rule_id, reason, needs_ai) if the job is a hard no, a soft note, or needs a JD read.

    rule_id is None when the job does not fail a hard rule.
    rule_id "role_partial" is a discussion note, not a hard no.
    needs_ai is True when code cannot decide (e.g. weak site-work wording).
    """
    text = haystack(job)
    location = job.get("location") or ""

    if rules.target_locations and location_mismatch(location, rules.target_locations):
        return (
            "location",
            f"Location {location!r} is outside the target "
            f"({', '.join(rules.target_locations)}).",
            False,
        )

    if rules.reject_pr_required and _hits(PR_PATTERNS, text) and not _hits(PR_SAFE_PATTERNS, text):
        return ("pr_or_citizenship", "The ad requires PR or citizenship.", False)

    if rules.reject_university and _hits(UNIVERSITY_PATTERNS, text):
        return ("university", "The role or employer looks like a university post.", False)

    if rules.reject_site_work and _hits(SITE_STRONG_PATTERNS, text):
        return ("site_work", "The ad describes regular or site-based work.", False)

    if rules.reject_site_work and _hits(SITE_WEAK_PATTERNS, text):
        return (
            "site_work_uncertain",
            "The ad mentions site work; an AI read of the JD is needed to confirm whether it is regularly on site.",
            True,
        )

    for keyword in rules.extra_reject_keywords:
        if keyword and re.search(re.escape(keyword), text, re.I):
            return ("extra:" + keyword, f"Matched reject keyword {keyword!r}.", False)

    if target_roles:
        from Lib.Roles import match_target_roles

        status, role_reason = match_target_roles(job.get("title") or "", target_roles)
        if status == "mismatch":
            return ("role_mismatch", role_reason, False)
        if status == "partial":
            return ("role_partial", role_reason, False)

    return (None, None, False)


def _hits(patterns: tuple[re.Pattern[str], ...], text: str) -> bool:
    return any(pattern.search(text) for pattern in patterns)
