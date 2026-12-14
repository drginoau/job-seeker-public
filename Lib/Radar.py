"""Scan saved emails, parse jobs, dedupe, classify, and verify counts."""

from __future__ import annotations

import email
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from email import policy
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import parse_qs, unquote, urljoin, urlparse

from Lib.Filters import FilterRules, classify_against_rules, parse_job_filters
from Lib.Paths import scan_cursor_path
from Lib.Status import Status, is_applied_or_later, is_rejected
from Lib.Textutil import canonical_job_url, job_id_from_url, job_key, normalize_space, platform_from_url
from Lib.Tracker import load_rows, load_skipped_jobs

CAT_ALREADY_APPLIED = "already_applied"
CAT_ALREADY_REJECTED = "already_rejected"
CAT_HARD_NO = "hard_no"
CAT_REVIEW = "review"
CATEGORIES = (
    CAT_ALREADY_APPLIED,
    CAT_ALREADY_REJECTED,
    CAT_HARD_NO,
    CAT_REVIEW,
)

CATEGORY_LABELS_ZH = {
    CAT_ALREADY_APPLIED: "已确定并申请",
    CAT_ALREADY_REJECTED: "已确定不申请",
    CAT_HARD_NO: "未确定明确不符合",
    CAT_REVIEW: "未确定基本符合",
}
CATEGORY_LABELS_EN = {
    CAT_ALREADY_APPLIED: "Already applied",
    CAT_ALREADY_REJECTED: "Already decided not to apply",
    CAT_HARD_NO: "Undecided — clearly does not match",
    CAT_REVIEW: "Undecided — basically matches",
}

SENDER_DOMAINS = {
    "SEEK": ("seek.com", "seek.com.au", "seek.co.nz"),
    "LinkedIn": ("linkedin.com", "linkedinmail.com"),
    "Indeed": ("indeed.com", "indeedemail.com"),
}

EMAIL_SUFFIXES = {".eml", ".html", ".htm", ".txt"}


class VerificationError(ValueError):
    """Raised when email / job / category counts do not add up."""


@dataclass
class EmailFile:
    path: str
    platform: str
    message_id: str
    subject: str
    sender: str
    date: str
    body_html: str
    body_text: str


@dataclass
class JobAd:
    title: str
    company: str
    location: str
    link: str
    platform: str
    email_id: str
    job_id: str = ""
    source_file: str = ""
    snippet: str = ""
    category: str = ""
    rule_id: str = ""
    reason: str = ""
    needs_ai: bool = False
    already_in_tracker: bool = False
    shown: bool = True
    company_summary: str = ""
    role_summary: str = ""
    note: str = ""
    match_tier: str = ""
    borderline_reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Scan
# ---------------------------------------------------------------------------

def list_email_files(raw_dir: Path) -> list[Path]:
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Raw email folder not found: {raw_dir}")
    files = [
        path
        for path in sorted(raw_dir.iterdir())
        if path.is_file() and path.suffix.lower() in EMAIL_SUFFIXES
    ]
    return files


def scan_email(path: Path, default_platform: str = "") -> EmailFile:
    suffix = path.suffix.lower()
    if suffix == ".eml":
        return _scan_eml(path, default_platform)
    text = path.read_text(encoding="utf-8", errors="replace")
    html = text if suffix in {".html", ".htm"} or "<html" in text.lower() else ""
    body_text = text if not html else _strip_tags(html)
    platform = default_platform or detect_platform(text) or detect_platform(path.name)
    return EmailFile(
        path=str(path),
        platform=platform,
        message_id=path.stem,
        subject=path.stem,
        sender="",
        date="",
        body_html=html or text,
        body_text=body_text,
    )


def scan_directory(raw_dir: Path) -> list[EmailFile]:
    return [scan_email(path) for path in list_email_files(raw_dir)]


def _scan_eml(path: Path, default_platform: str) -> EmailFile:
    message = email.message_from_bytes(path.read_bytes(), policy=policy.default)
    subject = str(message.get("Subject") or "")
    sender = str(message.get("From") or "")
    date = str(message.get("Date") or "")
    message_id = str(message.get("Message-ID") or path.stem)
    html = ""
    text = ""
    if message.is_multipart():
        for part in message.walk():
            ctype = part.get_content_type()
            if ctype == "text/html" and not html:
                html = part.get_content()
            elif ctype == "text/plain" and not text:
                html_or_text = part.get_content()
                text = html_or_text if isinstance(html_or_text, str) else str(html_or_text)
    else:
        content = message.get_content()
        if message.get_content_type() == "text/html":
            html = content if isinstance(content, str) else str(content)
        else:
            text = content if isinstance(content, str) else str(content)
    if isinstance(html, bytes):
        html = html.decode("utf-8", "replace")
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    platform = (
        default_platform
        or detect_platform(sender)
        or detect_platform(subject)
        or detect_platform(html or text)
    )
    return EmailFile(
        path=str(path),
        platform=platform,
        message_id=message_id.strip("<>"),
        subject=subject,
        sender=sender,
        date=date,
        body_html=html,
        body_text=text or (_strip_tags(html) if html else ""),
    )


def detect_platform(text: str) -> str:
    lower = (text or "").lower()
    for platform, domains in SENDER_DOMAINS.items():
        if any(domain in lower for domain in domains):
            return platform
    if "seek" in lower:
        return "SEEK"
    if "linkedin" in lower:
        return "LinkedIn"
    if "indeed" in lower:
        return "Indeed"
    return ""


# ---------------------------------------------------------------------------
# Parse
# ---------------------------------------------------------------------------

_HREF_RE = re.compile(r"""href\s*=\s*['"]([^'"]+)['"]""", re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self.skip = True
        if tag in {"p", "div", "tr", "li", "br", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self.skip = False
        if tag in {"p", "div", "tr", "li", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def _strip_tags(html: str) -> str:
    parser = _TextExtractor()
    try:
        parser.feed(html)
        parser.close()
        text = "".join(parser.parts)
    except Exception:
        text = _TAG_RE.sub(" ", html)
    return _WS_RE.sub(" ", text).strip()


def parse_jobs(email_file: EmailFile) -> list[JobAd]:
    html = email_file.body_html or email_file.body_text
    platform = email_file.platform
    if platform == "SEEK":
        jobs = parse_seek(html)
    elif platform == "LinkedIn":
        jobs = parse_linkedin(html)
    elif platform == "Indeed":
        jobs = parse_indeed(html)
    else:
        jobs = parse_generic(html)
        if not jobs:
            # Try each platform parser in turn, then generic.
            for parser in (parse_seek, parse_linkedin, parse_indeed):
                jobs = parser(html)
                if jobs:
                    break
    if not jobs:
        jobs = parse_generic(html)
    result: list[JobAd] = []
    for job in jobs:
        job.email_id = email_file.message_id
        job.source_file = email_file.path
        if not job.platform:
            job.platform = platform or platform_from_url(job.link)
        if not job.job_id:
            job.job_id = job_id_from_url(job.link)
        job.title = normalize_space(job.title)
        job.company = normalize_space(job.company)
        job.location = normalize_space(job.location)
        if job.title and job.link:
            result.append(job)
    return result


def parse_all(email_files: Iterable[EmailFile]) -> list[JobAd]:
    jobs: list[JobAd] = []
    for email_file in email_files:
        jobs.extend(parse_jobs(email_file))
    return jobs


def parse_seek(html: str) -> list[JobAd]:
    def ok(url: str) -> bool:
        parsed = urlparse(url)
        host = parsed.netloc.lower()
        path = parsed.path.lower()
        if "seek." not in host:
            return False
        if "/job/" in path:
            return True
        return host.startswith("email.") and "/uni/ss/c/" in path

    return _parse_platform(html, platform="SEEK", url_test=ok)


def parse_linkedin(html: str) -> list[JobAd]:
    def ok(url: str) -> bool:
        host = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        query = urlparse(url).query.lower()
        return "linkedin." in host and ("/jobs/view/" in path or "currentjobid=" in query or "/jobs/" in path)

    return _parse_platform(html, platform="LinkedIn", url_test=ok)


def parse_indeed(html: str) -> list[JobAd]:
    def ok(url: str) -> bool:
        host = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        query = urlparse(url).query.lower()
        return "indeed." in host and ("viewjob" in path or "jk=" in query or "/rc/clk" in path or "/pagead/" in path)

    return _parse_platform(html, platform="Indeed", url_test=ok)


def parse_generic(html: str) -> list[JobAd]:
    def ok(url: str) -> bool:
        host = urlparse(url).netloc.lower()
        path = urlparse(url).path.lower()
        query = urlparse(url).query.lower()
        if any(key in host for key in ("seek.", "linkedin.", "indeed.")):
            return True
        return any(key in path or key in query for key in ("/job", "viewjob", "jk=", "currentjobid"))

    return _parse_platform(html, platform="", url_test=ok)


def _parse_platform(html: str, platform: str, url_test) -> list[JobAd]:
    structured = _parse_structured_blocks(html, platform)
    if structured:
        return structured
    anchored = _parse_anchor_jobs(html, platform, url_test)
    if anchored:
        return anchored
    markdown_cards = _parse_markdown_cards(html, platform, url_test)
    if markdown_cards:
        return markdown_cards
    return _parse_plain_text_jobs(html, platform, url_test)


_MD_IMG_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)", re.S)
_MD_SALARY_RE = re.compile(
    r"^(?:earn\s+)?\$[\d,]+|per\s+(?:year|annum)|\+\s*super\b|\bpackage\b|competitive\s+salary",
    re.I,
)
_MD_META_RE = re.compile(
    r"^(?:recently\s+posted|profile\s+salary\s+match|posted\s+on\s+.+|new\s+to\s+you)$",
    re.I,
)
_MD_BLOCKED_PHRASES = (
    "ask seek",
    "get full salary insight",
    "how much should i be earning",
    "rate your recent employer",
    "view more jobs",
    "edit frequency",
    "edit this alert",
    "unsubscribe",
    "privacy",
    "contact us",
    "download seek app",
    "how recommendations work",
    "was this email useful",
    "au.seek.com",
)


def _iter_markdown_links(text: str) -> list[tuple[str, str]]:
    """Extract top-level [body](url) links, handling nested ![img](...) inside body."""
    results: list[tuple[str, str]] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch == "[" and (i == 0 or text[i - 1] != "!"):
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if text[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if text[j] == "[":
                    depth += 1
                elif text[j] == "]":
                    depth -= 1
                j += 1
            if depth == 0 and j < n and text[j] == "(":
                pdepth = 1
                k = j + 1
                while k < n and pdepth > 0:
                    if text[k] == "(":
                        pdepth += 1
                    elif text[k] == ")":
                        pdepth -= 1
                    k += 1
                if pdepth == 0:
                    body = text[i + 1 : j - 1]
                    url = re.sub(r"\s+", "", text[j + 1 : k - 1])
                    results.append((body, url))
                    i = k
                    continue
        i += 1
    return results


def _parse_markdown_cards(text: str, platform: str, url_test) -> list[JobAd]:
    """Parse Outlook-converted Markdown job cards such as '[| | | | Title ...](https://safelinks...)'."""
    if not text or "<a " in text.lower():
        return []
    jobs: list[JobAd] = []
    seen: set[str] = set()
    for body, raw_url in _iter_markdown_links(text):
        if not raw_url.lower().startswith("http"):
            continue
        link = _clean_url(raw_url)
        if not url_test(link) or link in seen:
            continue
        cleaned = _MD_IMG_RE.sub("", body)
        raw_lines = [ln.strip() for ln in cleaned.splitlines()]
        lines: list[str] = []
        bullets: list[str] = []
        for ln in raw_lines:
            ln = re.sub(r"^[\|\-\s]+$", "", ln)
            ln = re.sub(r"^[\|\s]+", "", ln).strip()
            if not ln:
                continue
            if ln.startswith("* ") or ln.startswith("- "):
                bullets.append(normalize_space(ln[2:]))
                continue
            lines.append(normalize_space(ln))
        if not lines:
            continue
        joined_low = " ".join(lines).lower()
        if joined_low in {"yes", "no", "seek"} or any(p in joined_low for p in _MD_BLOCKED_PHRASES):
            continue
        info_lines = [
            ln for ln in lines if not _MD_META_RE.match(ln) and not _MD_SALARY_RE.search(ln)
        ]
        if not info_lines:
            continue
        title = info_lines[0]
        company = info_lines[1] if len(info_lines) > 1 else ""
        location = info_lines[2] if len(info_lines) > 2 else _guess_location(" ".join(info_lines))
        if not title or (not company and not location):
            continue
        seen.add(link)
        jobs.append(
            JobAd(
                title=title,
                company=company,
                location=location,
                link=link,
                platform=platform or platform_from_url(link),
                email_id="",
                job_id=job_id_from_url(link),
                snippet="; ".join(bullets),
            )
        )
    return jobs


def _parse_plain_text_jobs(text: str, platform: str, url_test) -> list[JobAd]:
    """Fallback for Outlook plain-text / converted alerts containing bare URLs or <https://...>."""
    if not text or "<a " in text.lower():
        return []
    url_re = re.compile(r"<?(https?://[^\s<>'\"]+)>?", re.I)
    lines = [line.strip() for line in text.splitlines()]
    jobs: list[JobAd] = []
    seen_urls: set[str] = set()
    for idx, line in enumerate(lines):
        for match in url_re.finditer(line):
            link = _clean_url(match.group(1))
            if not url_test(link) or link in seen_urls:
                continue
            seen_urls.add(link)
            prev_lines = [normalize_space(lines[j]) for j in range(max(0, idx - 3), idx) if lines[j].strip()]
            title = prev_lines[-1] if prev_lines else ""
            company = ""
            location = ""
            if len(prev_lines) >= 2:
                meta = prev_lines[-2]
                if " - " in meta:
                    company, _, location = meta.partition(" - ")
                elif "," in meta:
                    company, _, location = meta.partition(",")
                else:
                    company = meta
            if not title:
                continue
            jobs.append(
                JobAd(
                    title=title,
                    company=normalize_space(company),
                    location=normalize_space(location) or _guess_location(" ".join(prev_lines)),
                    link=link,
                    platform=platform or platform_from_url(link),
                    email_id="",
                    job_id=job_id_from_url(link),
                )
            )
    return jobs


def _iter_job_blocks(html: str) -> list[tuple[str, str]]:
    """Yield (attr_text, inner_html) for each class="job" / data-job block, nesting-aware."""
    start_re = re.compile(
        r"<(div|article|tr|li)\b([^>]*\b(?:class|data-job|data-platform)\s*=\s*['\"][^'\"]*job[^'\"]*['\"][^>]*)>",
        re.I,
    )
    blocks: list[tuple[str, str]] = []
    pos = 0
    while True:
        match = start_re.search(html, pos)
        if not match:
            break
        tag, attrs = match.group(1), match.group(2)
        depth = 1
        cursor = match.end()
        open_re = re.compile(rf"<{tag}\b", re.I)
        close_re = re.compile(rf"</{tag}\s*>", re.I)
        while depth and cursor < len(html):
            nxt_open = open_re.search(html, cursor)
            nxt_close = close_re.search(html, cursor)
            if not nxt_close:
                break
            if nxt_open and nxt_open.start() < nxt_close.start():
                depth += 1
                cursor = nxt_open.end()
            else:
                depth -= 1
                if depth == 0:
                    blocks.append((attrs, html[match.end():nxt_close.start()]))
                    cursor = nxt_close.end()
                    break
                cursor = nxt_close.end()
        pos = cursor if cursor > match.end() else match.end()
    return blocks


def _parse_structured_blocks(html: str, default_platform: str) -> list[JobAd]:
    """Prefer explicit <div class="job" data-*> fixtures and similar blocks."""
    jobs: list[JobAd] = []
    for attrs, body in _iter_job_blocks(html):
        attr_platform = _attr(attrs, "data-platform") or default_platform
        title = _attr(attrs, "data-title")
        company = _attr(attrs, "data-company")
        location = _attr(attrs, "data-location")
        link = _attr(attrs, "data-link") or _first_href(body)
        if not title:
            title = _first_link_text(body) or _tag_text(body, "h2") or _tag_text(body, "h3")
        if not company:
            company = _class_text(body, "company") or _attr(attrs, "data-company")
        if not location:
            location = _class_text(body, "location")
        if not title or not link:
            continue
        link = _clean_url(link)
        jobs.append(
            JobAd(
                title=title,
                company=company or "",
                location=location or "",
                link=link,
                platform=attr_platform or platform_from_url(link) or default_platform,
                email_id="",
                job_id=job_id_from_url(link),
                snippet=_strip_tags(body),
            )
        )
    return jobs


def _parse_anchor_jobs(html: str, platform: str, url_test) -> list[JobAd]:
    jobs: list[JobAd] = []
    seen: set[str] = set()
    # Table rows: <td><a href=job></a></td><td>company</td><td>location</td>
    row_re = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.I | re.S)
    for row_html in row_re.findall(html):
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row_html, flags=re.I | re.S)
        if not cells:
            continue
        href, title = _first_anchor(cells[0])
        if not href or not url_test(_clean_url(href)):
            continue
        link = _clean_url(href)
        if link in seen:
            continue
        seen.add(link)
        company = _strip_tags(cells[1]) if len(cells) > 1 else ""
        location = _strip_tags(cells[2]) if len(cells) > 2 else ""
        jobs.append(
            JobAd(
                title=_strip_tags(title or cells[0]),
                company=company,
                location=location,
                link=link,
                platform=platform or platform_from_url(link),
                email_id="",
                job_id=job_id_from_url(link),
            )
        )
    # Loose anchors.
    for href, title in _iter_anchors(html):
        link = _clean_url(href)
        if not url_test(link) or link in seen:
            continue
        if not title or title.lower() in {"view job", "apply", "see job", "click here", "here"}:
            continue
        seen.add(link)
        company, location = _nearby_company_location(html, href)
        jobs.append(
            JobAd(
                title=title,
                company=company,
                location=location,
                link=link,
                platform=platform or platform_from_url(link),
                email_id="",
                job_id=job_id_from_url(link),
            )
        )
    return jobs


def _attr(attr_text: str, name: str) -> str:
    match = re.search(rf"""\b{re.escape(name)}\s*=\s*['"]([^'"]+)['"]""", attr_text, re.I)
    return match.group(1).strip() if match else ""


def _class_text(html: str, class_name: str) -> str:
    match = re.search(
        rf"""<(?:div|span|td|p|li)\b[^>]*class\s*=\s*['"][^'"]*\b{re.escape(class_name)}\b[^'"]*['"][^>]*>(.*?)</(?:div|span|td|p|li)>""",
        html,
        flags=re.I | re.S,
    )
    return _strip_tags(match.group(1)) if match else ""


def _tag_text(html: str, tag: str) -> str:
    match = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", html, flags=re.I | re.S)
    return _strip_tags(match.group(1)) if match else ""


def _first_href(html: str) -> str:
    match = _HREF_RE.search(html)
    return match.group(1) if match else ""


def _first_link_text(html: str) -> str:
    _, title = _first_anchor(html)
    return title


def _first_anchor(html: str) -> tuple[str, str]:
    match = re.search(r"""<a\b[^>]*href\s*=\s*['"]([^'"]+)['"][^>]*>(.*?)</a>""", html, re.I | re.S)
    if not match:
        return "", ""
    return match.group(1), _strip_tags(match.group(2))


def _iter_anchors(html: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for match in re.finditer(r"""<a\b[^>]*href\s*=\s*['"]([^'"]+)['"][^>]*>(.*?)</a>""", html, re.I | re.S):
        found.append((match.group(1), _strip_tags(match.group(2))))
    return found


def _unwrap_safelink(url: str) -> str:
    """Decode Outlook SafeLinks (safelinks.protection.outlook.com/?url=...)."""
    parsed = urlparse(url)
    if "safelinks.protection.outlook.com" in parsed.netloc.lower():
        qs = parse_qs(parsed.query)
        target = (qs.get("url") or [""])[0]
        if target:
            return unquote(target).strip()
    return url


def _clean_url(url: str) -> str:
    text = _unwrap_safelink(url.replace("&amp;", "&").strip())
    # LinkedIn / Indeed tracking wrappers often include the real URL as a query value.
    parsed = urlparse(text)
    if "linkedin.com" in parsed.netloc.lower() and "/jobs/view/" in parsed.path:
        # Drop tracking query for a stable id, keep the path.
        job_id = job_id_from_url(text)
        if job_id:
            return f"https://www.linkedin.com/jobs/view/{job_id}"
    return text


def _nearby_company_location(html: str, href: str) -> tuple[str, str]:
    idx = html.find(href)
    if idx < 0:
        return "", ""
    window = html[idx : idx + 1200]
    text = _strip_tags(window)
    # After the title, the next two non-empty short lines are often company, location.
    lines = [normalize_space(line) for line in re.split(r"[\n\r]+", _plain_window(window))]
    lines = [line for line in lines if line]
    company = lines[1] if len(lines) > 1 else ""
    location = lines[2] if len(lines) > 2 else ""
    # Guard: if the "company" looks like a URL, drop it.
    if company.lower().startswith("http"):
        company = ""
    return company, location or _guess_location(text)


def _plain_window(html: str) -> str:
    cleaned = re.sub(r"<br\s*/?>", "\n", html, flags=re.I)
    cleaned = re.sub(r"</(?:div|p|li|td|tr|h1|h2|h3)>", "\n", cleaned, flags=re.I)
    return _strip_tags(cleaned)


def _guess_location(text: str) -> str:
    match = re.search(
        r"\b(?:Melbourne|Sydney|Brisbane|Perth|Adelaide|Canberra|Hobart|Darwin|Auckland|Wellington)"
        r"(?:\s+(?:VIC|NSW|QLD|WA|SA|TAS|NT|ACT|NZ))?(?:\s+\d{4})?\b",
        text,
        re.I,
    )
    return match.group(0) if match else ""


# ---------------------------------------------------------------------------
# Dedupe
# ---------------------------------------------------------------------------

def dedupe(
    jobs: list[JobAd],
    tracker_rows: list[dict[str, Any]] | None = None,
    earlier: list[dict[str, Any]] | None = None,
) -> tuple[list[JobAd], list[JobAd]]:
    """Drop intra-run duplicates. Return (unique_jobs, intra_duplicates).

    Tracker / earlier-log matches stay in unique_jobs so they can be classified
    as already applied or already rejected.
    """
    unique: list[JobAd] = []
    duplicates: list[JobAd] = []
    seen_ids: set[str] = set()
    seen_keys: set[str] = set()
    for job in jobs:
        keys = set()
        if job.job_id:
            keys.add("id:" + job.job_id)
        if job.link:
            keys.add("url:" + canonical_job_url(job.link))
        if job.company and job.title:
            keys.add("key:" + job_key(job.company, job.title))
        if keys & seen_ids or (job_key(job.company, job.title) in seen_keys and job.company and job.title):
            duplicates.append(job)
            continue
        seen_ids.update(keys)
        if job.company and job.title:
            seen_keys.add(job_key(job.company, job.title))
        unique.append(job)
    # Attach tracker flags; do not drop.
    index = _tracker_index(tracker_rows or [], earlier or [])
    for job in unique:
        match = _match_index(job, index)
        if match is not None:
            job.already_in_tracker = True
            job.reason = job.reason or match.get("reason", "")
            job.snippet = match.get("status") or job.snippet
    return unique, duplicates


def _tracker_index(
    tracker_rows: list[dict[str, Any]], earlier: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for row in tracker_rows:
        company = str(row.get("Company") or "")
        title = str(row.get("Job Title") or "")
        website = str(row.get("Website") or row.get("col_12") or "")
        link = str(row.get("Job URL") or "")
        if not link:
            for value in row.values():
                text = str(value or "")
                if text.startswith("http") and any(p in text.lower() for p in ("/job", "viewjob", "linkedin.com/jobs", "jk=")):
                    link = text
                    break
        status_raw = row.get("Status") or ""
        try:
            status = Status.parse(status_raw) if status_raw else None
        except ValueError:
            status = None
        applied = str(row.get("Applied") or "")
        entries.append(
            {
                "job_id": job_id_from_url(link) or str(row.get("job_id") or ""),
                "key": job_key(company, title) if company and title else "",
                "link": link or website,
                "status": status.value if status else "",
                "applied": applied,
                "source": "tracker",
                "job_no": str(row.get("Job No.") or ""),
            }
        )
    for item in earlier:
        company = str(item.get("company") or item.get("Company") or "")
        title = str(item.get("title") or item.get("Job Title") or "")
        link = str(item.get("link") or "")
        entries.append(
            {
                "job_id": str(item.get("job_id") or job_id_from_url(link)),
                "key": job_key(company, title) if company and title else "",
                "link": link,
                "status": str(item.get("category") or item.get("status") or ""),
                "applied": "",
                "source": "log",
                "job_no": str(item.get("job_no") or ""),
            }
        )
    return entries


def _match_index(job: JobAd, index: list[dict[str, Any]]) -> dict[str, Any] | None:
    for entry in index:
        if job.job_id and entry["job_id"] and job.job_id == entry["job_id"]:
            return entry
        if job.link and entry["link"] and canonical_job_url(job.link) == canonical_job_url(entry["link"]):
            return entry
        if job.company and job.title and entry["key"] and job_key(job.company, job.title) == entry["key"]:
            return entry
    return None


def load_earlier_logs(logs_dir: Path) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    if not logs_dir.is_dir():
        return jobs
    for path in sorted(logs_dir.glob("Radar *.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        jobs.extend(payload.get("jobs") or [])
    return jobs


# ---------------------------------------------------------------------------
# Classify
# ---------------------------------------------------------------------------

def classify_jobs(
    jobs: list[JobAd],
    tracker_rows: list[dict[str, Any]],
    rules: FilterRules,
    earlier: list[dict[str, Any]] | None = None,
    target_roles: list[str] | None = None,
) -> list[JobAd]:
    index = _tracker_index(tracker_rows, earlier or [])
    classified: list[JobAd] = []
    for job in jobs:
        match = _match_index(job, index)
        if match is not None:
            job.already_in_tracker = True
            status_raw = match.get("status") or ""
            status = None
            try:
                if status_raw:
                    status = Status.parse(status_raw)
            except ValueError:
                status = None
            applied_yes = str(match.get("applied") or "").lower() in {"yes", "y"}
            if status and is_applied_or_later(status) or applied_yes:
                job.category = CAT_ALREADY_APPLIED
                job.reason = f"Already in the tracker as {status.value if status else 'Applied'} (Job No. {match.get('job_no')})."
                job.shown = False
                classified.append(job)
                continue
            if status and is_rejected(status):
                job.category = CAT_ALREADY_REJECTED
                job.reason = f"Already in the tracker as {status.value} (Job No. {match.get('job_no')})."
                job.shown = False
                classified.append(job)
                continue
            # In-progress tracker row: not shown again, counted in review.
            job.category = CAT_REVIEW
            job.reason = f"Already listed in the tracker as {status_raw or 'Found'} (Job No. {match.get('job_no')})."
            job.shown = False
            classified.append(job)
            continue

        rule_id, reason, needs_ai = classify_against_rules(
            job.as_dict(), rules, target_roles=target_roles
        )
        if rule_id == "role_partial":
            job.category = CAT_REVIEW
            job.rule_id = rule_id
            job.reason = reason or ""
            job.note = reason or ""
            job.needs_ai = False
            job.shown = True
            job.match_tier = "borderline"
            job.borderline_reason = reason or ""
        elif rule_id and not needs_ai:
            job.category = CAT_HARD_NO
            job.rule_id = rule_id
            job.reason = reason or ""
            job.needs_ai = False
            job.shown = False
        elif needs_ai:
            # Uncertain hard rule: still go to the user, with the reason attached.
            job.category = CAT_REVIEW
            job.rule_id = rule_id or ""
            job.reason = reason or ""
            job.needs_ai = True
            job.shown = True
            job.match_tier = "borderline"
            job.borderline_reason = reason or ""
        else:
            job.category = CAT_REVIEW
            job.reason = "Passed the keyword rules; present to the user."
            job.needs_ai = False
            job.shown = True
            job.match_tier = "exact"
            job.borderline_reason = ""
        classified.append(job)
    return classified


# ---------------------------------------------------------------------------
# Verify + run
# ---------------------------------------------------------------------------

def verify_counts(
    email_count: int,
    extracted_count: int,
    unique_jobs: list[JobAd],
    expected_emails: int | None = None,
    expected_extracted: int | None = None,
) -> dict[str, int]:
    counts = {cat: 0 for cat in CATEGORIES}
    for job in unique_jobs:
        if job.category not in counts:
            raise VerificationError(f"Job {job.title!r} has unknown category {job.category!r}")
        counts[job.category] += 1
    total = sum(counts.values())
    if total != len(unique_jobs):
        raise VerificationError(
            f"Category total {total} does not equal unique job count {len(unique_jobs)}"
        )
    if expected_emails is not None and email_count != expected_emails:
        raise VerificationError(f"Email count {email_count} != expected {expected_emails}")
    if expected_extracted is not None and extracted_count != expected_extracted:
        raise VerificationError(
            f"Extracted job count {extracted_count} != expected {expected_extracted}"
        )
    counts["emails"] = email_count
    counts["extracted"] = extracted_count
    counts["unique"] = len(unique_jobs)
    return counts


def language_code(language: str | None) -> str:
    text = (language or "zh").strip().lower()
    return "zh" if text.startswith("zh") else "en"


def category_label(category: str, language: str) -> str:
    labels = CATEGORY_LABELS_ZH if language_code(language) == "zh" else CATEGORY_LABELS_EN
    return labels.get(category, category)


RULE_LABELS_ZH = {
    "location": "地点不符",
    "pr_or_citizenship": "要求 PR 或公民身份",
    "university": "大学岗位",
    "site_work": "经常去工地或驻场",
    "site_work_uncertain": "工地相关，需读 JD",
    "role_mismatch": "职位与所求明显不符",
    "role_partial": "职位与所求部分相关",
}
RULE_LABELS_EN = {
    "location": "Location does not match",
    "pr_or_citizenship": "Requires PR or citizenship",
    "university": "University role",
    "site_work": "Regular or site-based work",
    "site_work_uncertain": "Mentions site work; JD review needed",
    "role_mismatch": "Title clearly unrelated to the target roles",
    "role_partial": "Title only partly related to the target roles",
}


def rule_label(rule_id: str, language: str) -> str:
    if not rule_id:
        return ""
    table = RULE_LABELS_ZH if language_code(language) == "zh" else RULE_LABELS_EN
    if rule_id in table:
        return table[rule_id]
    if rule_id.startswith("extra:"):
        keyword = rule_id.split(":", 1)[1]
        if language_code(language) == "zh":
            return f"命中排除词「{keyword}」"
        return f"Matched excluded keyword {keyword!r}"
    return rule_id


class RenderError(ValueError):
    """Raised when a discuss list cannot be rendered."""


def is_summary_valid(text: str) -> tuple[bool, str]:
    """A summary must be one non-empty line, about 40 Chinese characters or 25 English words."""
    raw = text or ""
    if raw.strip() == "":
        return False, "missing"
    if "\n" in raw or "\r" in raw:
        return False, "more than one line"
    stripped = raw.strip()
    if re.search(r"\[[A-Za-z][A-Za-z0-9 _/-]{0,40}\]", stripped):
        return False, "placeholder still present"
    cjk = len(re.findall(r"[\u4e00-\u9fff]", stripped))
    if cjk:
        compact = re.sub(r"\s+", "", stripped)
        if len(compact) > 44:
            return False, "longer than about 40 Chinese characters"
    else:
        words = re.findall(r"[A-Za-z0-9']+", stripped)
        if len(words) > 25:
            return False, "longer than about 25 English words"
    return True, ""


_WEEKDAYS_ZH = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
_WEEKDAYS_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _weekday_label(day_str: str, lang: str) -> str:
    text = (day_str or "").strip()
    if text:
        try:
            dt = datetime.fromisoformat(text[:10])
            idx = dt.weekday()
            return _WEEKDAYS_ZH[idx] if lang == "zh" else _WEEKDAYS_EN[idx]
        except ValueError:
            pass
    idx = datetime.now().astimezone().weekday()
    return _WEEKDAYS_ZH[idx] if lang == "zh" else _WEEKDAYS_EN[idx]


def _format_window_span(start: str, end: str, lang: str) -> str:
    def _short(val: str) -> str:
        s = (val or "").strip()
        if not s:
            return ""
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            return dt.strftime("%m-%d %H:%M")
        except ValueError:
            return s

    ws = _short(start)
    we = _short(end)
    if ws and we:
        return f"（{ws} 至 {we}）" if lang == "zh" else f" ({ws} to {we})"
    return ""


def _is_borderline(job: JobAd | dict[str, Any]) -> bool:
    data = job.as_dict() if isinstance(job, JobAd) else job
    tier = str(data.get("match_tier") or "").strip().lower()
    if tier == "borderline":
        return True
    if tier == "exact":
        return False
    return bool(data.get("needs_ai") or data.get("rule_id") == "role_partial")


def _borderline_reason_text(job: JobAd | dict[str, Any], lang: str) -> str:
    data = job.as_dict() if isinstance(job, JobAd) else job
    explicit = str(data.get("borderline_reason") or "").strip()
    if explicit:
        return explicit
    rule_id = str(data.get("rule_id") or "").strip()
    reason = str(data.get("reason") or data.get("note") or "").strip()
    if rule_id and not reason:
        return rule_label(rule_id, lang)
    return reason


def format_job_heading(index: int, job: JobAd | dict, language: str) -> list[str]:
    """Return the single heading line: [01. Company, Title, Location](link) (+ borderline reason)."""
    lang = language_code(language)
    data = job.as_dict() if isinstance(job, JobAd) else job
    title = str(data.get("title") or "").strip()
    company = str(data.get("company") or "").strip()
    location = str(data.get("location") or "").strip()
    link = str(data.get("link") or "").strip()
    parts = [f"{index:02d}. {company}" if company else f"{index:02d}."]
    if title:
        parts.append(title)
    if location:
        parts.append(location)
    label = ", ".join(parts)
    line = f"[{label}]({link})" if link else label
    if _is_borderline(data):
        reason = _borderline_reason_text(data, lang)
        if reason:
            line += f"（{reason}）" if lang == "zh" else f" ({reason})"
    return [line]


def group_rejections(jobs: list[JobAd] | list[dict], language: str) -> list[str]:
    grouped: dict[str, list[str]] = {}
    for job in jobs:
        data = job.as_dict() if isinstance(job, JobAd) else job
        if data.get("category") != CAT_HARD_NO:
            continue
        rule_id = data.get("rule_id") or "other"
        grouped.setdefault(rule_id, []).append(data.get("company") or data.get("title") or "")
    lines: list[str] = []
    for rule_id, companies in grouped.items():
        label = rule_label(rule_id, language)
        names = "、".join(companies) if language_code(language) == "zh" else ", ".join(companies)
        if language_code(language) == "zh":
            lines.append(f"  - {label}：{len(companies)}（{names}）")
        else:
            lines.append(f"  - {label}: {len(companies)} ({names})")
    return lines


def format_run_summary(payload: dict[str, Any], language: str) -> str:
    lang = language_code(language)
    counts = payload.get("counts") or {}
    emails = payload.get("email_count", counts.get("emails", 0))
    unique = counts.get("unique", 0)
    jobs = payload.get("jobs") or []

    if jobs:
        exact_n = 0
        borderline_n = 0
        hard_no_n = 0
        decided_n = 0
        for j in jobs:
            data = j.as_dict() if isinstance(j, JobAd) else j
            cat = data.get("category")
            if cat == CAT_HARD_NO:
                hard_no_n += 1
            elif cat in {CAT_ALREADY_APPLIED, CAT_ALREADY_REJECTED}:
                decided_n += 1
            elif cat == CAT_REVIEW:
                if not data.get("shown", True):
                    decided_n += 1
                elif _is_borderline(data):
                    borderline_n += 1
                else:
                    exact_n += 1
    else:
        exact_n = counts.get(CAT_REVIEW, 0)
        borderline_n = 0
        hard_no_n = counts.get(CAT_HARD_NO, 0)
        decided_n = counts.get(CAT_ALREADY_APPLIED, 0) + counts.get(CAT_ALREADY_REJECTED, 0)

    weekday = _weekday_label(str(payload.get("day") or ""), lang)
    span = _format_window_span(
        str(payload.get("window_start") or ""),
        str(payload.get("window_end") or ""),
        lang,
    )
    if lang == "zh":
        lines = [
            f"{weekday}岗位清单{span}",
            f"扫描：{emails} 封邮件，去重后 {unique} 个岗位",
            f"完全符合：{exact_n}",
            f"不符合：{hard_no_n}",
            f"模棱两可：{borderline_n}",
            f"已投/已跳过：{decided_n}",
        ]
        return "\n".join(lines)
    lines = [
        f"{weekday} Job List{span}",
        f"Scanned: {emails} emails, {unique} unique jobs",
        f"Exact match: {exact_n}",
        f"Not a match: {hard_no_n}",
        f"Borderline: {borderline_n}",
        f"Applied/Skipped: {decided_n}",
    ]
    return "\n".join(lines)


def discuss_jobs(jobs: list[JobAd] | list[dict]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for job in jobs:
        data = job.as_dict() if isinstance(job, JobAd) else dict(job)
        if data.get("category") == CAT_REVIEW and data.get("shown", True):
            items.append(data)
    return items


def format_review_list(
    jobs: list[JobAd] | list[dict],
    language: str = "zh",
    *,
    require_summaries: bool = False,
) -> str:
    review = discuss_jobs(jobs)
    lang = language_code(language)
    if not review:
        return "没有需要讨论的岗位。" if lang == "zh" else "No jobs to discuss."

    exact_items = [job for job in review if not _is_borderline(job)]
    borderline_items = [job for job in review if _is_borderline(job)]
    ordered = exact_items + borderline_items

    errors: list[str] = []

    def _render_group(items: list[dict[str, Any]], start_idx: int) -> list[str]:
        if not items:
            return ["无" if lang == "zh" else "None"]
        out: list[str] = []
        for offset, job in enumerate(items):
            idx = start_idx + offset
            block: list[str] = format_job_heading(idx, job, lang)
            company_summary = (job.get("company_summary") or "").strip()
            role_summary = (job.get("role_summary") or "").strip()
            if require_summaries:
                for label, value in (("company_summary", company_summary), ("role_summary", role_summary)):
                    ok, why = is_summary_valid(value)
                    if not ok:
                        errors.append(f"{idx:02d}. {job.get('title')} {label}: {why}")
            if company_summary or require_summaries:
                prefix = "公司：" if lang == "zh" else "Company: "
                block.append(prefix + company_summary)
            if role_summary or require_summaries:
                prefix = "岗位：" if lang == "zh" else "Role: "
                block.append(prefix + role_summary)
            if out:
                out.append("")
            out.extend(block)
        return out

    lines: list[str] = []
    lines.append("以下是完全符合要求的：" if lang == "zh" else "Exact matches:")
    lines.extend(_render_group(exact_items, 1))
    lines.append("")
    lines.append("以下是模棱两可的：" if lang == "zh" else "Borderline matches:")
    lines.extend(_render_group(borderline_items, 1 + len(exact_items)))

    if errors:
        raise RenderError("Cannot render the discuss list:\n" + "\n".join(errors))

    if ordered:
        ask = "投哪几个？" if lang == "zh" else "Which ones would you like to apply for?"
        lines.append("")
        lines.append(ask)
    return "\n".join(lines)



def format_user_report(payload: dict[str, Any], language: str, *, require_summaries: bool = False) -> str:
    summary = format_run_summary(payload, language)
    listing = format_review_list(payload.get("jobs") or [], language, require_summaries=require_summaries)
    return summary + "\n\n" + listing


def discuss_path(root_or_jobs_dir: Path, day: str) -> Path:
    """Return the discuss-list path under Data/Jobs, or inside a Jobs directory."""
    base = Path(root_or_jobs_dir)
    filename = f"Discuss {day}.json"

    def _named(parent: Path, desired: str) -> Path | None:
        if not parent.is_dir():
            return None
        folded = " ".join(re.sub(r"[-_]+", " ", desired).casefold().split())
        for child in parent.iterdir():
            if child.is_dir() and " ".join(re.sub(r"[-_]+", " ", child.name).casefold().split()) == folded:
                return child
        return None

    data = _named(base, "Data")
    if data is not None:
        jobs = _named(data, "Jobs")
        if jobs is not None:
            return jobs / filename
    if base.name.casefold() == "jobs":
        return base / filename
    jobs = _named(base, "Jobs")
    if jobs is not None:
        return jobs / filename
    return base / "Jobs" / filename


def write_discuss_file(payload: dict[str, Any], path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {
        "day": payload.get("day", ""),
        "window_start": payload.get("window_start", ""),
        "window_end": payload.get("window_end", ""),
        "language": payload.get("language", "zh"),
        "email_count": payload.get("email_count"),
        "extracted_count": payload.get("extracted_count"),
        "counts": payload.get("counts"),
        "jobs": [
            {
                "job_id": job.get("job_id", ""),
                "title": job.get("title", ""),
                "company": job.get("company", ""),
                "location": job.get("location", ""),
                "platform": job.get("platform", ""),
                "link": job.get("link", ""),
                "rule_id": job.get("rule_id", ""),
                "reason": job.get("reason", ""),
                "note": job.get("note", ""),
                "needs_ai": job.get("needs_ai", False),
                "match_tier": job.get("match_tier", ""),
                "borderline_reason": job.get("borderline_reason", ""),
                "company_summary": job.get("company_summary", ""),
                "role_summary": job.get("role_summary", ""),
                "category": job.get("category", CAT_REVIEW),
                "shown": job.get("shown", True),
            }
            for job in discuss_jobs(payload.get("jobs") or [])
        ],
        "hard_no": [
            {
                "job_id": job.get("job_id", ""),
                "title": job.get("title", ""),
                "company": job.get("company", ""),
                "rule_id": job.get("rule_id", ""),
                "reason": job.get("reason", ""),
            }
            for job in (payload.get("jobs") or [])
            if job.get("category") == CAT_HARD_NO
        ],
    }
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def load_discuss_file(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def merge_discuss_summaries(payload: dict[str, Any], discuss: dict[str, Any]) -> dict[str, Any]:
    """Copy company_summary / role_summary from the discuss file onto payload jobs."""
    by_id: dict[str, dict] = {}
    by_key: dict[str, dict] = {}
    for item in discuss.get("jobs") or []:
        if item.get("job_id"):
            by_id[item["job_id"]] = item
        key = f"{item.get('company','')}|{item.get('title','')}"
        by_key[key] = item
    merged_jobs = []
    for job in payload.get("jobs") or []:
        row = dict(job)
        hit = (by_id.get(row.get("job_id") or "") if row.get("job_id") else None) or by_key.get(
            f"{row.get('company','')}|{row.get('title','')}"
        )
        if hit:
            row["company_summary"] = hit.get("company_summary", "")
            row["role_summary"] = hit.get("role_summary", "")
            if hit.get("match_tier"):
                row["match_tier"] = hit.get("match_tier", "")
            if hit.get("borderline_reason"):
                row["borderline_reason"] = hit.get("borderline_reason", "")
            if hit.get("note") and not row.get("note"):
                row["note"] = hit.get("note", "")
        merged_jobs.append(row)
    updated = dict(payload)
    updated["jobs"] = merged_jobs
    return updated


def render_discuss(discuss_path: Path, payload: dict[str, Any] | None = None) -> str:
    discuss = load_discuss_file(discuss_path)
    language = discuss.get("language") or "zh"
    if payload is None:
        # Render from the discuss file alone: rebuild a minimal payload for the header.
        payload = {
            "day": discuss.get("day", ""),
            "window_start": discuss.get("window_start", ""),
            "window_end": discuss.get("window_end", ""),
            "email_count": discuss.get("email_count"),
            "extracted_count": discuss.get("extracted_count"),
            "counts": discuss.get("counts") or {},
            "jobs": list(discuss.get("jobs") or []) + [
                {**item, "category": CAT_HARD_NO, "shown": False} for item in (discuss.get("hard_no") or [])
            ],
            "language": language,
        }
    else:
        payload = merge_discuss_summaries(payload, discuss)
        payload["language"] = language
    return format_user_report(payload, language, require_summaries=True)


def run_radar(
    raw_dir: Path,
    tracker_path: Path,
    filters_path: Path,
    logs_dir: Path | None = None,
    language: str = "zh",
    target_roles: list[str] | None = None,
    discuss_file: Path | None = None,
    day: str = "",
    window_start: str = "",
    window_end: str = "",
) -> dict[str, Any]:
    email_files = scan_directory(raw_dir)
    extracted = parse_all(email_files)
    tracker_rows = load_rows(tracker_path) if tracker_path.is_file() else []
    earlier = load_earlier_logs(logs_dir) if logs_dir else []
    skipped = load_skipped_jobs(tracker_path)
    skipped_as_earlier = [
        {
            "company": s.get("company", ""),
            "title": s.get("title", ""),
            "link": s.get("link", ""),
            "job_id": s.get("job_id", ""),
            "category": Status.SKIPPED.value,
        }
        for s in skipped
    ]
    unique, duplicates = dedupe(extracted, tracker_rows, earlier + skipped_as_earlier)
    rules = parse_job_filters(filters_path)
    classified = classify_jobs(
        unique, tracker_rows, rules, earlier + skipped_as_earlier, target_roles=target_roles
    )
    counts = verify_counts(len(email_files), len(extracted), classified)
    stamp = day or Path(raw_dir).name
    payload = {
        "raw_dir": str(raw_dir),
        "day": stamp,
        "window_start": window_start,
        "window_end": window_end,
        "language": language_code(language),
        "target_roles": list(target_roles or []),
        "emails": [email_file.path for email_file in email_files],
        "email_count": len(email_files),
        "extracted_count": len(extracted),
        "duplicate_count": len(duplicates),
        "counts": counts,
        "jobs": [job.as_dict() for job in classified],
        "filters": rules.as_dict(),
        "generated_at": datetime.now().astimezone().isoformat(),
    }
    payload["summary"] = format_run_summary(payload, language)
    payload["review_list"] = format_review_list(classified, language, require_summaries=False)
    payload["user_report"] = payload["summary"] + "\n\n" + payload["review_list"]
    if discuss_file is not None:
        write_discuss_file(payload, discuss_file)
        payload["discuss_file"] = str(discuss_file)
    return payload


def write_log(payload: dict[str, Any], logs_dir: Path, day: str) -> Path:
    logs_dir.mkdir(parents=True, exist_ok=True)
    language = payload.get("language") or "zh"
    path = logs_dir / f"Radar {day}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path = logs_dir / f"Radar {day}.md"
    if language_code(language) == "zh":
        heading = f"# 雷达记录 {day}"
        discuss_heading = "## 拿来讨论的岗位"
    else:
        heading = f"# Radar log {day}"
        discuss_heading = "## Jobs to discuss"
    lines = [
        heading,
        "",
        format_run_summary(payload, language),
        "",
        discuss_heading,
        "",
        payload.get("review_list") or format_review_list(payload.get("jobs") or [], language),
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return path
