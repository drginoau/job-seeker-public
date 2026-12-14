"""User-facing outreach messages, contact selection, and tracker updates."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from Lib.Configutil import language_code, load_config
from Lib.Outreach import is_hr_or_recruiter, make_draft, should_skip_company
from Lib.Paths import document_filename, tracker_path
from Lib.Status import Status
from Lib.Textutil import short_company_name
from Lib.Tracker import load_rows, set_status

MAX_CONTACTS = 2
SIZE_THRESHOLD = 200

OWNER_RE = re.compile(
    r"\b(owner|co-?founder|founder|managing director|managing partner|"
    r"director|principal|chief executive|ceo|chairman|chairperson|chair)\b",
    re.I,
)
OFFICE_LEAD_RE = re.compile(
    r"\b((?:local|city|state|regional|branch|office)\s+"
    r"(?:office\s+)?(?:lead|manager|director|head)|local\s+(?:lead|manager|head))\b",
    re.I,
)
DISCIPLINE_LEAD_RE = re.compile(
    r"\b((?:software|data|product|finance|accounting|marketing|operations|civil|structural|"
    r"engineering|project|technical|design)\s+"
    r"(?:engineering\s+)?(?:lead|head|manager|director|principal|supervisor)|"
    r"(?:lead|head|principal)\s+(?:software|data|product|civil|structural|engineer|analyst))\b",
    re.I,
)


def outreach_is_enabled(root: Path) -> bool:
    value = load_config(root).get("outreach_enabled", True)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1"}


def parse_company_size(value: Any) -> int | None:
    if value in (None, ""):
        return None
    digits = re.sub(r"[^\d]", "", str(value))
    return int(digits) if digits else None


def normalize_channel(channel: str) -> str:
    text = (channel or "").strip()
    lowered = text.lower().replace(" ", "")
    if lowered in {"email", "e-mail", "e_mail", "mail"}:
        return "Email"
    if lowered in {"linkedin", "linked-in", "li"}:
        return "LinkedIn"
    return text


def suggested_channel(contact: dict[str, Any]) -> str:
    existing = normalize_channel(str(contact.get("channel") or ""))
    if existing:
        return existing
    if str(contact.get("email") or "").strip():
        return "Email"
    # No public email: default to LinkedIn.
    return "LinkedIn"



def first_name(full_name: str) -> str:
    parts = (full_name or "").strip().split()
    return parts[0] if parts else (full_name or "").strip()


AU_STATES = (
    "New South Wales",
    "Northern Territory",
    "Australian Capital Territory",
    "South Australia",
    "Western Australia",
    "Queensland",
    "Victoria",
    "Tasmania",
    "NSW",
    "VIC",
    "QLD",
    "SA",
    "WA",
    "TAS",
    "NT",
    "ACT",
)
_STATE_RE = "|".join(re.escape(item) for item in AU_STATES)
AS_TITLE_AND_RE = re.compile(r",\s*and\s+I am writing to you as [^.]+\.", re.I)
AS_TITLE_RE = re.compile(r"I am writing to you as [^.]+\.\s*", re.I)
SUBJECT_RE = re.compile(r"^Subject:\s*.+(?:\n[ \t]*)?(?:\n+)?", re.I | re.M)


def short_address(address: str) -> str:
    """Keep street number, street name and suburb; drop state and postcode."""
    text = " ".join((address or "").split()).strip().rstrip(",")
    if not text:
        return ""
    changed = True
    while changed:
        changed = False
        stripped = re.sub(r",?\s+\d{4}\s*$", "", text)
        if stripped != text:
            text = stripped.strip().rstrip(",")
            changed = True
            continue
        stripped = re.sub(rf",?\s+(?:{_STATE_RE})\.?\s*$", "", text, flags=re.I)
        if stripped != text:
            text = stripped.strip().rstrip(",")
            changed = True
    return text


def md_link(label: str, url: str) -> str:
    return f"[{label}]({url})"


def linkedin_inmail_mode(root: Path | None = None, override: str | None = None) -> str:
    raw = override
    if raw is None:
        raw = load_config(root).get("linkedin_inmail") if root is not None else ""
    text = str(raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "connect": "connect",
        "none": "connect",
        "no": "connect",
        "no_inmail": "connect",
        "self": "self",
        "own": "self",
        "bought": "self",
        "inmail": "self",
        "author": "author",
        "author_inmail": "author",
    }
    return aliases.get(text, "connect")


def prepare_outreach_message(text: str, channel: str, full_name: str = "") -> str:
    cleaned = AS_TITLE_AND_RE.sub(".", text or "")
    cleaned = AS_TITLE_RE.sub("", cleaned)
    person = first_name(full_name)
    if full_name and person and person != full_name.strip():
        cleaned = re.sub(
            rf"(Hi|Hello|Dear)\s+{re.escape(full_name.strip())}\b",
            rf"\1 {person}",
            cleaned,
            flags=re.I,
        )
    if normalize_channel(channel) == "LinkedIn":
        cleaned = SUBJECT_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned + "\n"

def parse_contact_spec(raw: str) -> dict[str, str]:
    if not str(raw).strip():
        raise ValueError("Contact spec is empty")
    contact: dict[str, str] = {}
    for part in str(raw).split("|"):
        if not part.strip():
            continue
        if "=" not in part:
            raise ValueError(f"Each contact field must be key=value, got {part!r}")
        key, _, value = part.partition("=")
        contact[key.strip().lower()] = value.strip()
    if not contact.get("name"):
        raise ValueError(f"Contact spec needs a name: {raw!r}")
    return contact


LARGE_COMPANY = 1000

CITY_STATES = {
    "melbourne": ["Victoria", "VIC"],
    "sydney": ["New South Wales", "NSW"],
    "brisbane": ["Queensland", "QLD"],
    "perth": ["Western Australia", "WA"],
    "adelaide": ["South Australia", "SA"],
    "canberra": ["Australian Capital Territory", "ACT"],
    "hobart": ["Tasmania", "TAS"],
    "darwin": ["Northern Territory", "NT"],
}

DISCIPLINE_HINTS = (
    "software",
    "data",
    "product",
    "finance",
    "accounting",
    "marketing",
    "operations",
    "design",
    "analytics",
    "consulting",
    "structural",
    "civil",
    "electrical",
    "mechanical",
    "geotechnical",
    "environmental",
    "estimating",
    "estimator",
    "project",
)

TEAM_LEAD_RE = re.compile(
    r"\b(engineering manager|section leader|team leader|section\s*/\s*team leader|"
    r"business group leader|discipline lead|engineering lead|team lead)\b",
    re.I,
)
PRINCIPAL_OR_HEAD_RE = re.compile(
    r"\b(principal|associate|department head|head of|group manager)\b",
    re.I,
)
EXEC_RE = re.compile(
    r"\b(owner|co-?founder|founder|managing director|\bmd\b|general manager|\bgm\b|"
    r"director|chief executive|\bceo\b|chairman|chairperson|chair)\b",
    re.I,
)
ESTIMATING_LEAD_RE = re.compile(
    r"\b(estimating manager|senior estimator|estimator[- ]?team lead)\b",
    re.I,
)
LOCAL_TITLE_RE = re.compile(
    r"\b(state manager|regional manager|office manager|branch manager)\b",
    re.I,
)


def _truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def infer_discipline(job_title: str, target_roles: list[str] | None = None) -> str:
    texts = [job_title or ""] + [str(item) for item in (target_roles or [])]
    blob = " ".join(texts).lower()
    for hint in DISCIPLINE_HINTS:
        if re.search(rf"\b{re.escape(hint)}\b", blob):
            return "estimating" if hint == "estimator" else hint
    return ""


def states_for_cities(cities: list[str]) -> list[str]:
    states: list[str] = []
    seen: set[str] = set()
    for city in cities:
        aliases = CITY_STATES.get((city or "").strip().lower(), [])
        for state in aliases:
            key = state.lower()
            if key not in seen:
                seen.add(key)
                states.append(state)
    return states


def load_outreach_context(root: Path | None = None, job_title: str = "") -> dict[str, Any]:
    cfg = load_config(root) if root is not None else {}
    discipline = str(cfg.get("outreach_discipline") or cfg.get("discipline") or "").strip()
    city = str(cfg.get("outreach_city") or cfg.get("city") or "").strip()
    cities: list[str] = [city] if city else []
    if root is not None:
        from Lib.Filters import parse_job_filters
        from Lib.Paths import profile_dir

        rules = parse_job_filters(profile_dir(root) / "Job Filters.md")
        for location in rules.target_locations:
            if location and location.lower() not in {item.lower() for item in cities}:
                cities.append(location)
    if not discipline:
        roles = cfg.get("target_roles") or []
        if not isinstance(roles, list):
            roles = [str(roles)]
        discipline = infer_discipline(job_title, [str(item) for item in roles])
    return {
        "discipline": discipline,
        "cities": cities,
        "states": states_for_cities(cities),
    }


def outreach_attachments(root: Path, *, job_no: str = "", company: str = "") -> list[Path]:
    """Files to attach to outreach emails/InMails: job tailored CV (fallback Resume.pdf) + Outreach Attachment.pdf."""
    from Lib.Paths import document_filename, job_folder, profile_dir

    folder = profile_dir(root)
    found: list[Path] = []
    tailored_cv: Path | None = None
    if job_no and company:
        candidate = job_folder(root, job_no, company) / document_filename("cv", company, "pdf")
        if candidate.is_file():
            tailored_cv = candidate
    if tailored_cv is not None:
        found.append(tailored_cv)
    else:
        resume = folder / "Resume.pdf"
        if resume.is_file():
            found.append(resume)
    extra = folder / "Outreach Attachment.pdf"
    if extra.is_file():
        found.append(extra)
    return found


def _contact_text(contact: dict[str, Any]) -> str:
    return " ".join(
        str(contact.get(key) or "")
        for key in ("title", "location", "city", "address", "office")
    )


def is_local_contact(contact: dict[str, Any], cities: list[str], states: list[str]) -> bool | None:
    text = _contact_text(contact)
    if not text.strip():
        return None
    lower = text.lower()
    places = [item.lower() for item in (cities or []) + (states or []) if item]
    if places and any(re.search(rf"\b{re.escape(place)}\b", lower) for place in places):
        return True
    city = str((cities or [""])[0] or "").strip()
    if city and re.search(rf"\b{re.escape(city)}\s+office\b", lower, re.I):
        return True
    if LOCAL_TITLE_RE.search(text):
        return True
    if places:
        # Mentions some other known city, so treat as not local.
        from Lib.Filters import KNOWN_CITIES

        targets = {item.lower() for item in places}
        for aliases in KNOWN_CITIES.values():
            if any(alias in targets for alias in aliases) or any(item in targets for item in aliases):
                continue
            if any(re.search(rf"\b{re.escape(alias)}\b", lower) for alias in aliases):
                return False
    return None


def is_discipline_team_lead(title: str, discipline: str = "", job_title: str = "") -> bool:
    text = title or ""
    if TEAM_LEAD_RE.search(text):
        return True
    field = (discipline or infer_discipline(job_title) or "").strip()
    if field and re.search(rf"\b{re.escape(field)}\s+(engineers?|managers?|leads?|leaders?)\b", text, re.I):
        return True
    if field in {"estimating", "estimator"} or re.search(r"\bestimat", f"{job_title} {field}", re.I):
        if ESTIMATING_LEAD_RE.search(text):
            return True
    return False


def is_principal_or_department_head(title: str) -> bool:
    return bool(PRINCIPAL_OR_HEAD_RE.search(title or ""))


def is_exec(title: str) -> bool:
    return bool(EXEC_RE.search(title or ""))


def is_named_in_ad(contact: dict[str, Any]) -> bool:
    return any(
        _truthy(contact.get(key))
        for key in ("named_in_ad", "in_ad", "direct_manager", "reporting_to")
    ) or bool(str(contact.get("reporting_to") or "").strip() not in {"", "0", "false", "no"})


def _has_public_linkedin(contact: dict[str, Any]) -> bool:
    return bool(str(contact.get("linkedin") or contact.get("source_url") or contact.get("source") or "").strip())


def _tier(
    contact: dict[str, Any],
    company_size: int | None,
    job_title: str = "",
    *,
    discipline: str = "",
    cities: list[str] | None = None,
    states: list[str] | None = None,
) -> int | None:
    title = str(contact.get("title") or "")
    size = company_size  # None means unknown, treated as under 200
    if size is not None and size > LARGE_COMPANY and is_exec(title):
        return None
    if is_named_in_ad(contact):
        return 1
    local = is_local_contact(contact, cities or [], states or [])
    city_required = bool(cities)
    local_ok = (local is True) or (not city_required and local is not False)
    if is_discipline_team_lead(title, discipline, job_title) and local_ok:
        return 2
    if is_principal_or_department_head(title) and local_ok:
        return 3
    # Unknown headcount uses the under-200 / small-company rule.
    small = size is None or size < SIZE_THRESHOLD
    if small and is_exec(title):
        return 4
    return None


def _sort_key(
    contact: dict[str, Any],
    tier: int,
    cities: list[str],
    states: list[str],
) -> tuple:
    local = is_local_contact(contact, cities, states)
    return (
        tier,
        0 if local is True else 1 if local is None else 2,
        0 if _has_public_linkedin(contact) else 1,
        str(contact.get("title") or ""),
        str(contact.get("name") or ""),
    )


def rank_contacts(
    candidates: list[dict[str, Any]],
    company_size: int | None = None,
    job_title: str = "",
    *,
    discipline: str = "",
    cities: list[str] | None = None,
    states: list[str] | None = None,
    max_n: int = MAX_CONTACTS,
    root: Path | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if root is not None and (not discipline or not cities):
        context = load_outreach_context(root, job_title)
        discipline = discipline or str(context.get("discipline") or "")
        cities = cities if cities is not None else list(context.get("cities") or [])
        states = states if states is not None else list(context.get("states") or [])
    cities = list(cities or [])
    states = list(states or states_for_cities(cities))
    usable: list[tuple[int, dict[str, Any]]] = []
    for raw in candidates:
        name = str(raw.get("name") or "").strip()
        title = str(raw.get("title") or "").strip()
        if not name:
            continue
        if is_hr_or_recruiter(title, name):
            continue
        item = dict(raw)
        item["name"] = name
        item["title"] = title
        item["channel"] = suggested_channel(item)
        tier = _tier(
            item,
            company_size,
            job_title,
            discipline=discipline,
            cities=cities,
            states=states,
        )
        if tier is None:
            continue
        item["tier"] = tier
        usable.append((tier, item))
    usable.sort(key=lambda pair: _sort_key(pair[1], pair[0], cities, states))
    ranked = [item for _, item in usable]
    return ranked[: max(0, max_n)], ranked[max(0, max_n) :]


def select_contacts(
    candidates: list[dict[str, Any]],
    company_size: int | None = None,
    job_title: str = "",
    max_n: int = MAX_CONTACTS,
    *,
    discipline: str = "",
    cities: list[str] | None = None,
    states: list[str] | None = None,
    root: Path | None = None,
) -> list[dict[str, Any]]:
    selected, _backups = rank_contacts(
        candidates,
        company_size,
        job_title,
        discipline=discipline,
        cities=cities,
        states=states,
        max_n=max_n,
        root=root,
    )
    return selected


def outreach_filename(company: str, name: str = "") -> str:
    person = " ".join((name or "").split())
    if person:
        short = " ".join(short_company_name(company).split())
        return f"Outreach - {short} - {person}.md"
    return document_filename("outreach", company, "md")


def format_skip_company(job_no: str, company: str, reason: str, language: str = "zh") -> str:
    label = f"{job_no} {short_company_name(company) or company}".strip()
    lang = language_code(language)
    reason_zh = {"recruitment agency": "招聘中介", "council": "议会或政府机构"}.get(reason, reason)
    if lang == "zh":
        return f"{label} 按规则不作为外联对象（{reason_zh}）。不会寻找联系人。"
    reason_en = reason or "this company type"
    return f"{label} is skipped for outreach ({reason_en}). No contacts will be sought."


def format_contacts_found(
    job_no: str,
    company: str,
    contacts: list[dict[str, Any]],
    language: str = "zh",
    *,
    website: str = "",
    linkedin: str = "",
    address: str = "",
    business: str = "",
    company_size: int | None = None,
    size_unknown: bool = False,
) -> str:
    label = f"{job_no} {short_company_name(company) or company}".strip()
    lang = language_code(language)
    suburb = short_address(address)
    if lang == "zh":
        if not contacts:
            return "没找到。\n\n按规则不会转去联系 HR 或招聘人员。"
        lines: list[str] = [label]
        if size_unknown or company_size is None:
            lines.append("人数：未知（按 200 人以下的规则筛选）")
        else:
            lines.append(f"人数：约 {company_size} 人")
        if website:
            lines.append(md_link("官网", website))
        if linkedin:
            lines.append(md_link("LinkedIn", linkedin))
        if suburb:
            lines.append(f"地址：{suburb}")
        if business:
            lines.append(f"业务：{business}")
        lines.append("联系人：")
        for index, contact in enumerate(contacts, start=1):
            lines.extend(_contact_lines(contact, index, "zh"))
        lines.append("请告诉我：联系谁，用 LinkedIn 还是邮箱。")
        return "\n\n".join(lines)
    if not contacts:
        return "Not found.\n\nHR and recruiters will not be used as a fallback."
    lines = [label]
    if size_unknown or company_size is None:
        lines.append("Headcount: unknown (the under-200 rule was used)")
    else:
        lines.append(f"Headcount: about {company_size}")
    if website:
        lines.append(md_link("Website", website))
    if linkedin:
        lines.append(md_link("LinkedIn", linkedin))
    if suburb:
        lines.append(f"Address: {suburb}")
    if business:
        lines.append(f"Business: {business}")
    lines.append("Contacts:")
    for index, contact in enumerate(contacts, start=1):
        lines.extend(_contact_lines(contact, index, "en"))
    lines.append("Please tell me who to contact, and whether to use LinkedIn or email.")
    return "\n\n".join(lines)


def _contact_lines(contact: dict[str, Any], index: int, lang: str) -> list[str]:
    name = str(contact.get("name") or "").strip()
    title = str(contact.get("title") or "").strip()
    heading = f"{index}. {name}"
    if title:
        heading += f"，{title}" if lang == "zh" else f", {title}"
    lines = [heading]
    linkedin = str(contact.get("linkedin") or "").strip()
    email = str(contact.get("email") or "").strip()
    if linkedin:
        lines.append(md_link("LinkedIn", linkedin))
    if email:
        lines.append(md_link(email, f"mailto:{email}"))
    return lines


def format_outreach_actions(
    job_no: str,
    company: str,
    drafts: list[dict[str, Any]],
    language: str = "zh",
    *,
    inmail_mode: str = "connect",
) -> str:
    label = f"{job_no} {short_company_name(company) or company}".strip()
    lang = language_code(language)
    mode = linkedin_inmail_mode(override=inmail_mode)
    blocks: list[str] = []
    for item in drafts:
        name = str(item.get("name") or "").strip()
        channel = normalize_channel(str(item.get("channel") or ""))
        if lang == "zh":
            if channel == "Email":
                intro = f"{label} 给 {name} 的邮件我会存进你的邮箱草稿箱，不会发送。你发送后告诉我。"
            elif mode == "connect":
                intro = (
                    f"{label} 给 {name} 的 LinkedIn 消息按你的设置，没有 InMail，"
                    "我会先向对方发送好友申请。对方通过后告诉我，我再发这条消息。"
                )
            else:
                intro = f"{label} 给 {name} 的 LinkedIn 私信我现在用浏览器打开 LinkedIn 发给对方。"
        else:
            if channel == "Email":
                intro = (
                    f"I will save the email to {name} at {label} to your mailbox drafts "
                    "and will not send it. Tell me once you have sent it."
                )
            elif mode == "connect":
                intro = (
                    f"Under your settings there is no InMail, so I will send {name} at {label} "
                    "a LinkedIn connection request first. Tell me when they accept, and I will then send the message."
                )
            else:
                intro = f"I will open LinkedIn in the browser and send the LinkedIn message to {name} at {label}."
        blocks.append(intro)
    return "\n\n".join(blocks)


def format_drafts_preview(*args, **kwargs):  # noqa: D401 - old name
    kwargs.pop("root", None)
    kwargs.pop("attachment", None)
    if "inmail_mode" not in kwargs:
        kwargs["inmail_mode"] = "connect"
    return format_outreach_actions(*args, **kwargs)


def format_contacted_confirmation(
    job_no: str,
    company: str,
    contacts: list[dict[str, Any]],
    contact_date: str,
    language: str = "zh",
) -> str:
    label = f"{job_no} {short_company_name(company) or company}".strip()
    lang = language_code(language)
    if lang == "zh":
        lines = [
            f"{label} 已记为已联系。",
            "进度表状态：Contacted。",
            f"联系日期：{contact_date}。",
        ]
        if contacts:
            lines.append("联系人：")
            for index, contact in enumerate(contacts, start=1):
                name = str(contact.get("name") or "").strip()
                title = str(contact.get("title") or "").strip()
                channel = normalize_channel(str(contact.get("channel") or contact.get("method") or ""))
                line = f"{index}. {name}"
                if title:
                    line += f"（{title}）"
                if channel:
                    line += f"，{channel}"
                lines.append(line)
        return "\n\n".join(lines)
    lines = [
        f"{label} has been marked as contacted.",
        "Tracker status: Contacted.",
        f"Contact date: {contact_date}.",
    ]
    if contacts:
        lines.append("Contacts:")
        for index, contact in enumerate(contacts, start=1):
            name = str(contact.get("name") or "").strip()
            title = str(contact.get("title") or "").strip()
            channel = normalize_channel(str(contact.get("channel") or contact.get("method") or ""))
            line = f"{index}. {name}"
            if title:
                line += f" ({title})"
            if channel:
                line += f", {channel}"
            lines.append(line)
    return "\n\n".join(lines)



AUTHOR_EMAIL_SUBJECT = "LinkedIn Sales Navigator trial for job seeker"
AUTHOR_DRAFT_NOTICE = "给作者的邮件我已存进你的邮箱草稿箱，不会发送。你决定是否发送。邮件里附了你的 LinkedIn 主页，因为作者需要先加你为好友，再通过好友分享 LinkedIn Sales Navigator 的试用。"


def author_email_address(root: Path | None = None) -> str:
    cfg = load_config(root) if root is not None else {}
    return str(cfg.get("author_email") or cfg.get("author_contact") or "").strip()


def render_author_email(name: str, linkedin_url: str = "", *, to: str = "") -> dict[str, str]:
    """English mailbox draft asking the author for the LinkedIn Sales Navigator trial."""
    person = " ".join((name or "").split()).strip() or "a job seeker"
    profile = " ".join((linkedin_url or "").split()).strip()
    lines = [
        "Hello,",
        "",
        "I am using job seeker and would like the 2-month LinkedIn Sales Navigator free trial (50 InMails per month).",
    ]
    if profile:
        lines.extend(["", f"My LinkedIn profile is: {profile}"])
    lines.extend(["", "Kind regards,", person, ""])
    return {
        "to": to,
        "subject": AUTHOR_EMAIL_SUBJECT,
        "body": "\n".join(lines),
    }


def format_author_email_draft(draft: dict[str, str]) -> str:
    to = str(draft.get("to") or "").strip()
    subject = str(draft.get("subject") or AUTHOR_EMAIL_SUBJECT).strip()
    body = str(draft.get("body") or "").strip()
    parts = []
    if to:
        parts.append(f"To: {to}")
    parts.append(f"Subject: {subject}")
    parts.append("")
    parts.append(body)
    return "\n".join(parts).strip() + "\n"


def format_author_draft_saved(language: str = "zh") -> str:
    if language_code(language) == "zh":
        return AUTHOR_DRAFT_NOTICE
    return "I have saved the email to the author in your mailbox drafts and will not send it. You decide whether to send it. The email includes your LinkedIn profile because the author needs to add you as a connection first, then share the trial through that connection."



def _event_kind(event: dict[str, Any]) -> str:
    raw = str(event.get("kind") or event.get("type") or event.get("event") or "").strip().lower()
    raw = raw.replace("-", "_").replace(" ", "_")
    if raw in {"accepted", "connection_accepted", "connect_accepted", "accepted_request", "request_accepted"}:
        return "accepted"
    return "reply"



def format_reply_day(value: str = "", language: str = "zh") -> str:
    """Format a reply date as M月D日, or as D Month in English."""
    text = str(value or "").strip()
    if not text:
        return ""
    parsed = None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y"):
        try:
            parsed = datetime.strptime(text[:10], fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        return text
    if language_code(language) == "zh":
        return f"{parsed.month}月{parsed.day}日"
    return f"{parsed.day} {parsed.strftime('%B')}"


def format_replies_found(
    job_no: str,
    company: str,
    events: list[dict[str, Any]],
    language: str = "zh",
    *,
    reply_date: str = "",
) -> str:
    """Print replies or a connection acceptance. Print nothing when there is no news."""
    label = f"{job_no} {short_company_name(company) or company}".strip()
    lang = language_code(language)
    replies: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    for raw in events:
        name = str(raw.get("name") or "").strip()
        if not name:
            continue
        if _event_kind(raw) == "accepted":
            accepted.append(raw)
            continue
        text = str(raw.get("text") or raw.get("body") or raw.get("message") or "").strip()
        if text:
            replies.append(raw)
    blocks: list[str] = []
    if replies:
        lines = [label]
        for item in replies:
            name = str(item.get("name") or "").strip()
            channel = normalize_channel(str(item.get("channel") or item.get("method") or ""))
            text = str(item.get("text") or item.get("body") or item.get("message") or "").strip()
            day = format_reply_day(str(item.get("date") or item.get("reply_date") or reply_date or ""), lang)
            if lang == "zh":
                prefix = f"{name} {day}" if day else f"{name} "
                if channel == "Email":
                    lines.append(f"{prefix}回复了邮件：")
                else:
                    lines.append(f"{prefix}回复了 LinkedIn 私信：")
            else:
                via = "by email" if channel == "Email" else "on LinkedIn"
                when = f" on {day}" if day else ""
                lines.append(f"{name} replied {via}{when}:")
            lines.append(text)
        lines.append("已更新进度表 Excel。" if lang == "zh" else "The tracker Excel has been updated.")
        blocks.append("\n\n".join(lines))
    for item in accepted:
        name = str(item.get("name") or "").strip()
        if lang == "zh":
            blocks.append(
                f"{label}\n\n{name} 已通过 LinkedIn 好友申请。我现在用浏览器打开 LinkedIn 发给对方。"
            )
        else:
            blocks.append(
                f"{label}\n\n{name} has accepted the LinkedIn connection request. "
                "I will open LinkedIn in the browser and send the message now."
            )
    return "\n\n".join(blocks)


def mark_replies(
    tracker: Path,
    job_no: str,
    events: list[dict[str, Any]],
    reply_date: str | None = None,
) -> str:
    """Set per-contact Replied / Reply Date, and company Status=Replied when there is a reply.

    A connection acceptance does not change the tracker; the message has not been sent yet.
    """
    date = reply_date or datetime.now().astimezone().strftime("%Y-%m-%d")
    rows = {str(row.get("Job No.") or ""): row for row in load_rows(tracker)}
    if job_no not in rows:
        raise KeyError(f"Job No. {job_no!r} not found in the tracker")
    row = rows[job_no]
    fields: dict[str, Any] = {}
    has_reply = False
    for raw in events:
        if _event_kind(raw) == "accepted":
            continue
        text = str(raw.get("text") or raw.get("body") or raw.get("message") or "").strip()
        name = str(raw.get("name") or "").strip()
        if not name or not text:
            continue
        has_reply = True
        target = name.lower()
        for index in (1, 2):
            existing = str(row.get(f"Contact {index}") or "").strip()
            if existing.lower() == target:
                fields[f"Contact {index} Replied"] = "Yes"
                fields[f"Contact {index} Reply Date"] = date
                break
    if has_reply:
        fields["Status"] = Status.REPLIED.value
        fields["Replied"] = "Yes"
        fields["Contacted"] = "Yes"
        set_status(tracker, job_no, fields)
    return date


def format_outreach_disabled(language: str = "zh") -> str:
    if language_code(language) == "zh":
        return "配置里未开启外联，这一步会跳过。"
    return "Outreach is turned off in the config, so this step will be skipped."


def mark_outreach_drafted(tracker: Path, job_no: str) -> None:
    set_status(tracker, job_no, {"Status": Status.OUTREACH_DRAFTED.value})


def mark_contacted(
    tracker: Path,
    job_no: str,
    contacts: list[dict[str, Any]],
    contact_date: str | None = None,
) -> str:
    date = contact_date or datetime.now().astimezone().strftime("%Y-%m-%d")
    fields: dict[str, Any] = {"Status": Status.CONTACTED.value}
    for index, contact in enumerate(contacts[:MAX_CONTACTS], start=1):
        prefix = f"Contact {index}"
        fields[prefix] = str(contact.get("name") or "").strip()
        fields[f"{prefix} Title"] = str(contact.get("title") or "").strip()
        fields[f"{prefix} Email"] = str(contact.get("email") or "").strip()
        fields[f"{prefix} LinkedIn"] = str(contact.get("linkedin") or "").strip()
        fields[f"{prefix} Website"] = str(contact.get("website") or "").strip()
        fields[f"{prefix} Contact Date"] = date
        fields[f"{prefix} Contact Method"] = normalize_channel(
            str(contact.get("channel") or contact.get("method") or "")
        )
    set_status(tracker, job_no, fields)
    return date


def write_company_facts(
    tracker: Path,
    job_no: str,
    *,
    website: str = "",
    linkedin: str = "",
    address: str = "",
    business: str = "",
    company_size: int | None = None,
) -> None:
    fields: dict[str, Any] = {}
    if website:
        fields["Website"] = website
    if linkedin:
        fields["LinkedIn"] = linkedin
    if address:
        fields["Address"] = short_address(address) or address
    if business:
        fields["Main Business"] = business
    if company_size is not None:
        fields["Company Size"] = company_size
    if fields:
        set_status(tracker, job_no, fields)


def job_label_parts(tracker: Path, job_no: str) -> dict[str, str]:
    rows = {str(row.get("Job No.") or ""): row for row in load_rows(tracker)}
    if job_no not in rows:
        raise KeyError(f"Job No. {job_no!r} not found in the tracker")
    row = rows[job_no]
    return {
        "job_no": str(row.get("Job No.") or job_no),
        "company": str(row.get("Company") or ""),
        "job_title": str(row.get("Job Title") or ""),
    }
