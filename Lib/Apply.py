"""Look up form answers, print apply-stage user messages, and update tracker status."""

from __future__ import annotations

import re

from pathlib import Path
from typing import Any

from Lib.Answers import append_qa, lookup_many
from Lib.Approve import job_label
from Lib.Configutil import language_code
from Lib.Paths import document_filename, job_folder, memory_path, profile_dir, tracker_path
from Lib.Pick import normalize_job_no, rows_for_jobs
from Lib.Status import Status
from Lib.Textutil import contains_cjk, short_company_name
from Lib.Tracker import load_rows, set_status

# A realistic Platform / LinkedIn Easy Apply set. Used when the caller does not pass questions.
DEFAULT_FORM_QUESTIONS = [
    "What is your full name?",
    "Do you have the legal right to work in Australia?",
    "What is your visa or work rights status?",
    "When can you start?",
    "What is your notice period?",
    "Do you have a driver's licence?",
    "Are you willing to undergo a background check?",
    "Are you able to relocate?",
    "What is your salary expectation?",
    "How many years of relevant experience do you have?",
    "Gender (EEO, optional)",
    "Ethnicity or racial identity (EEO, optional)",
    "Do you have a disability (EEO, optional)?",
    "Are you a veteran (EEO, optional)?",
]

# User-facing prompts in the product language. The form itself is still filled in English.
ASK_PROMPT_RULES: list[tuple[re.Pattern[str], dict[str, str]]] = [
    (re.compile(r"notice period|通知期", re.I), {"zh": "通知期多长？", "en": "What is your notice period?"}),
    (re.compile(r"salary|expect|期望薪资|薪资", re.I), {"zh": "期望薪资是多少？", "en": "What is your salary expectation?"}),
    (
        re.compile(r"years of (relevant )?experience|工作经验|相关经验", re.I),
        {"zh": "相关工作经验有多少年？", "en": "How many years of relevant experience do you have?"},
    ),
    (re.compile(r"\bgender\b|性别", re.I), {"zh": "性别是？（平等就业调查，可不填）", "en": "What is your gender? (EEO, optional)"}),
    (
        re.compile(r"ethnicity|racial identity|族裔|种族", re.I),
        {"zh": "族裔或种族是？（平等就业调查，可不填）", "en": "What is your ethnicity or racial identity? (EEO, optional)"},
    ),
    (
        re.compile(r"disability|残疾", re.I),
        {"zh": "是否有残疾？（平等就业调查，可不填）", "en": "Do you have a disability? (EEO, optional)"},
    ),
    (
        re.compile(r"veteran|退伍", re.I),
        {"zh": "是否为退伍军人？（平等就业调查，可不填）", "en": "Are you a veteran? (EEO, optional)"},
    ),
    (re.compile(r"full name|姓名", re.I), {"zh": "全名是？", "en": "What is your full name?"}),
    (
        re.compile(r"right to work|legal right to work|合法工作", re.I),
        {"zh": "是否有在澳大利亚合法工作的权利？", "en": "Do you have the legal right to work in Australia?"},
    ),
    (re.compile(r"visa|work rights|工作权限|签证", re.I), {"zh": "签证或工作权限是怎样的？", "en": "What is your visa or work rights status?"}),
    (re.compile(r"when can you start|到岗|入职", re.I), {"zh": "何时可以到岗？", "en": "When can you start?"}),
    (re.compile(r"licence|license|驾照", re.I), {"zh": "是否持有驾照？是哪一种？", "en": "Do you have a driver's licence?"}),
    (re.compile(r"background check|背景调查", re.I), {"zh": "是否愿意做背景调查？", "en": "Are you willing to undergo a background check?"}),
    (re.compile(r"relocat|搬迁", re.I), {"zh": "能否搬迁？可接受的通勤范围是多少？", "en": "Are you able to relocate?"}),
]


class FormAnswerError(ValueError):
    """An answer is not usable on an English application form."""


def ask_prompt(question: str, language: str = "zh") -> str:
    lang = language_code(language)
    for pattern, prompts in ASK_PROMPT_RULES:
        if pattern.search(question):
            return prompts.get(lang) or prompts["en"]
    return question if lang == "en" else f"请回答：{question}"


def assert_english_answer(answer: str, question: str = "") -> None:
    if contains_cjk(answer):
        label = question or "this field"
        raise FormAnswerError(
            f"Answer for {label!r} contains Chinese characters and cannot be used on an English form."
        )


def assert_english_answers(found: dict[str, dict]) -> None:
    for question, hit in (found or {}).items():
        assert_english_answer(str(hit.get("answer") or ""), question)


def record_user_answers(
    qa_path: Path,
    pairs: list[tuple[str, str]],
    job_no: str = "",
    *,
    english_form: bool = True,
) -> None:
    """Save the user's answers to Data/Memory/QA.md so the same question is not asked again."""
    for question, answer in pairs:
        if english_form:
            assert_english_answer(answer, question)
        append_qa(qa_path, question, answer, job_no=job_no)



def source_label(source: str, language: str) -> str:
    lang = language_code(language)
    if source == "memory":
        return "以往回答" if lang == "zh" else "previous answer"
    return "基本情况" if lang == "zh" else "applicant profile"


def format_ask_unknowns(
    job_no: str,
    company: str,
    unknown: list[str],
    language: str = "zh",
) -> str:
    label = f"{job_no} {short_company_name(company) or company}".strip()
    lang = language_code(language)
    if not unknown:
        if lang == "zh":
            return (
                f"{label} 的申请表所需答案都已在档案里找到。"
                "我现在开始填，填到提交前会停下来，不会提交。"
            )
        return (
            f"Every answer needed for the {label} application is already on file. "
            "I will start filling it in and stop before Submit. It will not be submitted."
        )
    if lang == "zh":
        lines = [
            f"{label} 的申请表里，有几项我这边没有现成的答案。请逐条回复。收到后我会继续填，不会提交。",
        ]
    else:
        lines = [
            f"The application form for {label} has a few questions I do not already have answers for. "
            "Please reply to each item. After that I will keep filling the form and will not submit it.",
        ]
    for index, question in enumerate(unknown, start=1):
        lines.append(f"{index}. {ask_prompt(question, lang)}")
    return "\n\n".join(lines)


def format_pre_submit_report(
    job_no: str,
    company: str,
    found: dict[str, dict],
    unknown: list[str],
    language: str = "zh",
    *,
    registered: bool = False,
    method: str = "Platform",
) -> str:
    label = f"{job_no} {short_company_name(company) or company}".strip()
    lang = language_code(language)
    if lang == "zh":
        status = "已注册，已填完" if registered else "已填完"
        if method == "Email":
            status = "已存草稿箱"
        lines = [
            f"{label} 的申请已填到提交前，没有点击 Submit。",
            f"状态：{status}",
        ]
        if unknown:
            lines.append("空白或待确认：")
            for question in unknown:
                lines.append(f"- {ask_prompt(question, lang)}")
        else:
            lines.append("没有空白项。")
        lines.append("请打开核对，确认无误后自己提交。提交后告诉我。")
        return "\n\n".join(lines)
    status = "registered and filled" if registered else "filled"
    if method == "Email":
        status = "saved in drafts"
    lines = [
        f"The application for {label} is filled up to, but not including, Submit.",
        f"Status: {status}",
    ]
    if unknown:
        lines.append("Left blank or still to confirm:")
        for question in unknown:
            lines.append(f"- {ask_prompt(question, lang)}")
    else:
        lines.append("No blank items.")
    lines.append("Please open it, review it, and submit it yourself. Tell me once you have submitted.")
    return "\n\n".join(lines)


def format_applied_confirmation(
    job_no: str,
    company: str,
    applied_date: str,
    language: str = "zh",
) -> str:
    label = f"{job_no} {short_company_name(company) or company}".strip()
    lang = language_code(language)
    if lang == "zh":
        lines = [
            f"{label} 已记为已投递。",
            f"进度表状态：Applied。申请日期：{applied_date}。",
        ]
    else:
        lines = [
            f"{label} has been marked as applied.",
            f"Tracker status: Applied. Applied date: {applied_date}.",
        ]
    return "\n\n".join(lines)


def load_job_row(tracker: Path, job_no: str) -> dict[str, Any]:
    return rows_for_jobs(tracker, [job_no])[0]


def filter_english_form_answers(result: dict[str, Any], *, english_form: bool = True) -> dict[str, Any]:
    found = dict(result.get("answers") or {})
    unknown = list(result.get("unknown") or [])
    unusable: list[str] = []
    if english_form:
        usable: dict[str, dict] = {}
        for question, hit in found.items():
            if contains_cjk(str(hit.get("answer") or "")):
                unusable.append(question)
                if question not in unknown:
                    unknown.append(question)
            else:
                usable[question] = hit
        found = usable
    out = dict(result)
    out["answers"] = found
    out["unknown"] = unknown
    out["unusable"] = unusable
    return out


def lookup_form(
    questions: list[str],
    root: Path,
    *,
    english_form: bool = True,
) -> dict[str, Any]:
    profile = profile_dir(root) / "Applicant Profile.md"
    qa = memory_path(root)
    result = lookup_many(questions, profile, qa)
    return filter_english_form_answers(result, english_form=english_form)


def start_filling(tracker: Path, job_no: str) -> None:
    row = load_job_row(tracker, job_no)
    set_status(tracker, str(row.get("Job No.") or job_no), {"Status": Status.FILLING.value})


def mark_ready_to_submit(tracker: Path, job_no: str, method: str | None = None) -> None:
    row = load_job_row(tracker, job_no)
    fields: dict[str, Any] = {"Status": Status.READY_TO_SUBMIT.value}
    if method:
        fields["Application Method"] = method
    elif row.get("Application Method"):
        fields["Application Method"] = row["Application Method"]
    set_status(tracker, str(row.get("Job No.") or job_no), fields)


def mark_applied(tracker: Path, job_no: str, applied_date: str | None = None) -> str:
    row = load_job_row(tracker, job_no)
    fields: dict[str, Any] = {"Status": Status.APPLIED.value}
    if applied_date:
        fields["Applied Date"] = applied_date
    set_status(tracker, str(row.get("Job No.") or job_no), fields)
    updated = load_job_row(tracker, job_no)
    return str(updated.get("Applied Date") or applied_date or "")


def paper_form_text(job: dict[str, Any], found: dict[str, dict], unknown: list[str]) -> str:
    label = job_label(job)
    title = str(job.get("Job Title") or "").strip()
    method = str(job.get("Application Method") or "").strip()
    platform = str(job.get("Platform") or "").strip()
    lines = [
        f"# Application form (simulated) — {label}",
        "",
        f"- Role: {title}",
        f"- Method: {method}" + (f" ({platform})" if platform else ""),
        "- This is a paper stand-in for the form. The live site was not opened.",
        "- The form is filled up to, but not including, Submit.",
        "",
        "## Filled",
    ]
    if found:
        for question, hit in found.items():
            lines.append(f"- {question}: {hit.get('answer')}")
    else:
        lines.append("- (none)")
    lines.extend(["", "## Left blank"])
    if unknown:
        for question in unknown:
            lines.append(f"- {question}")
    else:
        lines.append("- (none)")
    lines.append("")
    return "\n".join(lines)


def form_notes_path(root: Path, job_no: str, company: str) -> Path:
    folder = job_folder(root, job_no, company)
    return folder / document_filename("Application form", company, "md")
