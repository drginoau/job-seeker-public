"""Assemble the Cover Letter from the approved JSON and the fixed template."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import re

from Lib.Configutil import language_code
from Lib.CV import CVError, apply_cv_choices, build_cv_pdf, check_cv, load_cv
from Lib.Docs import DocumentError, build_cover_letter_pdf, check_letter, default_output_paths, find_banned
from Lib.Textutil import short_company_name
from Lib.Outline import (
    OutlineError,
    hydrate_fixed_outline,
    load_cover_letter_config,
    validate_outline,
)

LETTER_FIELDS = ("company", "job_title", "degree", "school", "name")

VISA_SENTENCE = (
    "I hold full working rights, "
    "a full VIC driver licence and a Working with Children Check."
)


def join_names(names: list[str]) -> str:
    items = [str(name).strip() for name in names if str(name).strip()]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + " and " + items[-1]



def format_letter_date(value: str | date | datetime | None = None) -> str:
    """Return '19 November 2026'. Avoid %-d so this works on Windows."""
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return f"{value.day} {value.strftime('%B %Y')}"
    text = str(value or "").strip()
    if text:
        return text
    today = datetime.now().date()
    return f"{today.day} {today.strftime('%B %Y')}"


def load_letter_config(
    root: Path | None = None,
    source: dict[str, Any] | Path | str | None = None,
) -> dict[str, Any]:
    """Load Profile/Cover Letter Config.yaml or normalize an explicit config dict/path."""
    if isinstance(source, dict):
        defaults = load_cover_letter_config(None)
        defaults.update(source)
        return defaults
    if isinstance(source, (Path, str)):
        p = Path(source)
        if p.is_file():
            import yaml

            loaded = yaml.safe_load(p.read_text(encoding="utf-8"))
            defaults = load_cover_letter_config(None)
            if isinstance(loaded, dict):
                defaults.update(loaded)
            return defaults
    return load_cover_letter_config(root)


def validate_letter(
    data: dict[str, Any],
    *,
    letter_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    outline = validate_outline(data)
    for key in LETTER_FIELDS:
        outline[key] = str(data.get(key) or outline.get(key) or "").strip()
        if not outline[key]:
            raise OutlineError(f"Cannot render the letter:\nMissing {key}")
    outline["city"] = str(data.get("city") or outline.get("city") or "").strip()
    outline["job_no"] = str(data.get("job_no") or outline.get("job_no") or "").strip()
    outline["date"] = format_letter_date(data.get("date") or outline.get("date"))
    closing_from_strongest = str((outline.get("strongest") or {}).get("closing") or "").strip()
    sentence = str(
        data.get("contribute_sentence")
        or outline.get("contribute_sentence")
        or closing_from_strongest
        or ""
    ).strip()
    if letter_config and letter_config.get("require_custom_closing"):
        if not sentence or "from day one" in sentence.lower():
            raise OutlineError(
                "Cover Letter Config requires a tailored Paragraph 3 closing sentence (strongest.closing / contribute_sentence), not generic 'from day one'"
            )
    if not sentence:
        sentence = f"This skill would help me contribute to {outline['company']} from day one."
    outline["contribute_sentence"] = sentence
    return outline


def _cap_first(name: str) -> str:
    if len(name) > 1 and name[0].islower():
        return name[0].upper() + name[1:]
    return name


def _inline(name: str) -> str:
    """Lower-case a skill name for use mid-sentence, keeping acronyms such as AI."""
    if len(name) > 1 and name[0].isupper() and not name[1].isupper():
        return name[0].lower() + name[1:]
    return name


def render_cover_letter(
    data: dict[str, Any],
    *,
    for_documents: bool = False,
    root: Path | None = None,
    letter_config: dict[str, Any] | Path | str | None = None,
) -> str:
    """Fill the fixed English template using user Cover Letter Config when present."""
    cfg = load_letter_config(root, letter_config)
    hydrated = hydrate_fixed_outline(data, root=root, letter_config=cfg)
    letter = validate_letter(hydrated, letter_config=cfg)
    skills = letter["skills"]
    three = join_names([_inline(skill["name"]) for skill in skills])
    four = join_names([_inline(skill["name"]) for skill in skills] + [_inline(letter["strongest"]["name"])])
    strongest = _inline(letter["strongest"]["name"])
    paragraph_refs = bool(for_documents or cfg.get("paragraph_refs"))
    if paragraph_refs:
        skill_sentence = f"My skills in {strongest} can help me contribute to this role (Paragraph 3)."
        experience_sentence = (
            f"I also have relevant experience in {three}, which closely match this role (Paragraph 2)."
        )
    else:
        skill_sentence = f"My skills in {strongest} can help me contribute to this role."
        experience_sentence = f"I also have relevant experience in {three}, which closely match this role."
    closing_rights = str(cfg.get("closing_rights_sentence") or "").strip()
    if not closing_rights and for_documents:
        closing_rights = VISA_SENTENCE
    rights = (closing_rights + " ") if closing_rights else ""
    sign_off = str(cfg.get("sign_off_name") or "").strip() or letter["name"]
    p1 = (
        f"I am applying for the {letter['job_title']} position at {letter['company']}. "
        f"I hold a {letter['degree']} from {letter['school']}. "
        f"{skill_sentence} {experience_sentence}"
    )
    p2_lines = ["My relevant experience is as follows:"]
    for skill in skills:
        p2_lines.append(f"- {skill['name']}: {skill['bullet']}")
    p3_lead = f"Beyond these, my most outstanding ability is {strongest}."
    p3_bullet = f"- {_cap_first(letter['strongest']['name'])}: {letter['strongest']['bullet']}"
    p4 = (
        f"In summary, I can bring {four} to {letter['company']}. "
        f"{rights}"
        "I would welcome the opportunity to discuss my application in an interview. "
        "Thank you for your time and consideration."
    )
    header = [letter["date"], "", "Hiring Manager", letter["company"]]
    if letter["city"]:
        header.append(letter["city"])
    parts = [
        "\n".join(header),
        f"Re: Application for {letter['job_title']}",
        "Dear Hiring Manager,",
        p1,
        "\n".join(p2_lines),
        p3_lead + "\n" + p3_bullet,
        letter["contribute_sentence"],
        p4,
        "Kind regards,\n" + sign_off,
    ]
    return "\n\n".join(parts) + "\n"


def validate_documents_letter(text: str, banned_names: list[str] | None = None) -> None:
    """Fail if a documents-step letter breaks a fixed phrase rule."""
    if re.search(r"\bin\s+China\b", text, re.I):
        raise DocumentError("Cover letter must not say 'in China'")
    hits = find_banned(text, banned_names or [])
    if hits:
        raise DocumentError(
            "Cover letter must not name the last company; write 'my last company': " + ", ".join(hits)
        )
    if not re.search(r"which closely match this role \(Paragraph 2\)\.", text):
        raise DocumentError("The experience-summary sentence must end with '(Paragraph 2)'")
    if not re.search(r"can help me contribute to this role \(Paragraph 3\)\.", text):
        raise DocumentError("The AI sentence must end with '(Paragraph 3)'")
    for phrase in (
        "full working rights",
        "driver licence",
        "Working with Children Check",
    ):
        if phrase not in text:
            raise DocumentError(
                "The final paragraph must state full working rights, "
                "a driver licence, and a Working with Children Check"
            )


def display_path(path: Path, root: Path | None = None) -> str:
    resolved = Path(path).resolve()
    if root is not None:
        try:
            return resolved.relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            pass
    return resolved.as_posix()


def format_pdf_ready_message(
    job_no: str,
    company: str,
    pdf_path: Path,
    language: str = "zh",
    *,
    root: Path | None = None,
    page_count: int | None = 1,
    cv_pdf_path: Path | None = None,
    cv_page_count: int | None = None,
) -> str:
    label = f"{job_no} {short_company_name(company) or company}".strip()
    shown = display_path(pdf_path, root)
    lang = language_code(language)
    if cv_pdf_path is not None:
        shown_cv = display_path(cv_pdf_path, root)
        if lang == "zh":
            cv_pages = f"{cv_page_count} 页" if cv_page_count else "已生成"
            cl_pages = "正好一页" if page_count == 1 else (f"{page_count} 页" if page_count else "已生成")
            return "\n\n".join(
                [
                    f"{label} 的定制 CV（{cv_pages}）和 Cover Letter（{cl_pages}）已生成。",
                    f"CV 路径：{shown_cv}\nCover Letter 路径：{shown}",
                    "请打开看一下。要改哪里直接告诉我，或回复定稿。",
                ]
            )
        cv_pages_en = f"{cv_page_count} page(s)" if cv_page_count else "ready"
        cl_pages_en = "1 page" if page_count == 1 else (f"{page_count} pages" if page_count else "ready")
        return "\n\n".join(
            [
                f"The tailored CV ({cv_pages_en}) and Cover Letter ({cl_pages_en}) for {label} are ready.",
                f"CV path: {shown_cv}\nCover Letter path: {shown}",
                "Please open them and take a look. Tell me what to change, or reply finalize to approve the final version.",
            ]
        )
    if lang == "zh":
        if page_count == 1:
            first = f"{label} 的 Cover Letter 已生成，PDF 正好一页。"
        elif page_count:
            first = f"{label} 的 Cover Letter 已生成，PDF 共 {page_count} 页。"
        else:
            first = f"{label} 的 Cover Letter 已生成。"
        return "\n\n".join(
            [
                first,
                f"路径：{shown}",
                "请打开看一下。要改哪里直接告诉我，或回复定稿。",
            ]
        )
    if page_count == 1:
        first = f"The Cover Letter for {label} is ready. The PDF is exactly one page."
    elif page_count:
        first = f"The Cover Letter for {label} is ready. The PDF has {page_count} pages."
    else:
        first = f"The Cover Letter for {label} is ready."
    return "\n\n".join(
        [
            first,
            f"Path: {shown}",
            "Please open it and take a look. Tell me what to change, or reply finalize to approve the final version.",
        ]
    )


def make_pdf(
    data: dict[str, Any],
    folder: Path,
    *,
    name: str = "",
    banned_names: list[str] | None = None,
    root: Path | None = None,
    language: str = "zh",
    cv_data: dict[str, Any] | Path | str | None = None,
    cv_docx: Path | str | None = None,
    jd_text: str | None = None,
    letter_config: dict[str, Any] | Path | str | None = None,
) -> dict[str, Any]:
    """Render the letter (and tailored CV when cv choices exist), write clean PDFs, and check them."""
    if name:
        data = dict(data)
        data["name"] = data.get("name") or name
    cfg = load_letter_config(root, letter_config)
    text = render_cover_letter(data, root=root, letter_config=cfg)
    sign_off = str(cfg.get("sign_off_name") or "").strip() or str(data.get("name") or name)
    company = str(data.get("company") or "").strip()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = default_output_paths(folder, company)
    paths["letter_text"].write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    pdf = build_cover_letter_pdf(text, paths["pdf"], candidate_name=sign_off)
    result = check_letter(text, banned_names=banned_names or [], pdf_path=pdf)

    cv_pdf: Path | None = None
    cv_docx_out: Path | None = None
    cv_check_dict: dict[str, Any] | None = None
    cv_page_count: int | None = None
    cv_ok = True

    if data.get("cv") is not None:
        source_cv = cv_data
        if source_cv is None and root is not None:
            candidate = Path(root) / "Profile" / "CV.yaml"
            if candidate.is_file():
                source_cv = candidate
        if source_cv is None:
            raise OutlineError("outline includes 'cv' choices, but no master CV (Profile/CV.yaml) was provided")
        try:
            master = load_cv(source_cv)
            tailored = apply_cv_choices(
                master,
                data["cv"],
                banned_names=banned_names,
                jd_text=jd_text,
            )
        except CVError as exc:
            raise OutlineError(str(exc)) from exc

        source_docx = Path(cv_docx) if cv_docx else (Path(root) / "Profile" / "Resume.docx" if root is not None else None)
        if source_docx is not None and source_docx.is_file():
            from Lib.CVDocx import convert_docx_to_pdf, find_soffice, tailor_docx

            cv_docx_out = tailor_docx(source_docx, tailored, master, paths["cv_docx"])
            if find_soffice() is not None:
                try:
                    cv_pdf = convert_docx_to_pdf(cv_docx_out, paths["cv_pdf"])
                    from Lib.Docs import pdf_page_count

                    cv_page_count = pdf_page_count(cv_pdf)
                except Exception:
                    cv_pdf = None
        if cv_pdf is None:
            cv_pdf, cv_page_count = build_cv_pdf(tailored, paths["cv_pdf"])
        cv_result = check_cv(tailored, banned_names=banned_names or [], pdf_path=cv_pdf)
        cv_check_dict = cv_result.as_dict()
        cv_ok = cv_result.ok

    overall_ok = result.ok and cv_ok
    payload: dict[str, Any] = {
        "ok": overall_ok,
        "text": text,
        "pdf": pdf,
        "cv_pdf": cv_pdf,
        "cv_docx": cv_docx_out,
        "letter_text": paths["letter_text"],
        "check": result.as_dict(),
        "cv_check": cv_check_dict,
        "message": "",
    }
    if not overall_ok:
        return payload
    payload["message"] = format_pdf_ready_message(
        str(data.get("job_no") or "").strip(),
        company,
        pdf,
        language,
        root=root,
        page_count=result.page_count,
        cv_pdf_path=cv_pdf,
        cv_page_count=cv_page_count,
    )
    return payload
