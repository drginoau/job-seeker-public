"""Confirm picked jobs from the tracker and queue the ones still waiting."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from Lib.Configutil import language_code
from Lib.Textutil import short_company_name
from Lib.Pending import add_item, clear_item, item_for_job
from Lib.Status import Status
from Lib.Tracker import load_rows, set_status

STATUS_MEANING_ZH = {
    Status.FOUND: "已记录",
    Status.DISCUSS: "待讨论",
    Status.PICKED: "排队等候",
    Status.DRAFTING: "开始写材料",
    Status.DRAFTS_READY: "草稿已备好",
    Status.APPROVED: "材料已同意",
    Status.FILLING: "正在填申请",
    Status.READY_TO_SUBMIT: "待你提交",
    Status.DRAFT_SAVED: "邮件草稿已存",
    Status.APPLIED: "已投递",
    Status.OUTREACH_DRAFTED: "外联草稿已写",
    Status.CONTACTED: "已联系",
    Status.REPLIED: "已回复",
    Status.REJECTED: "不申请",
    Status.SKIPPED: "已跳过",
}

STATUS_MEANING_EN = {
    Status.FOUND: "logged",
    Status.DISCUSS: "to discuss",
    Status.PICKED: "queued, waiting",
    Status.DRAFTING: "writing materials now",
    Status.DRAFTS_READY: "drafts ready",
    Status.APPROVED: "drafts approved",
    Status.FILLING: "filling the application",
    Status.READY_TO_SUBMIT: "ready for you to submit",
    Status.DRAFT_SAVED: "email draft saved",
    Status.APPLIED: "applied",
    Status.OUTREACH_DRAFTED: "outreach drafted",
    Status.CONTACTED: "contacted",
    Status.REPLIED: "replied",
    Status.REJECTED: "not applying",
    Status.SKIPPED: "skipped",
}


def normalize_job_no(value: str) -> str:
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return f"{int(digits):03d}" if digits else str(value).strip()


def join_labels(values: Iterable[str], language: str) -> str:
    items = [str(v).strip() for v in values if str(v).strip()]
    lang = language_code(language)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if lang == "zh":
        return "、".join(items)
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + " and " + items[-1]


def status_meaning(status: str | Status, language: str) -> str:
    parsed = Status.parse(status)
    table = STATUS_MEANING_ZH if language_code(language) == "zh" else STATUS_MEANING_EN
    return table[parsed]


def rows_for_jobs(tracker_path: Path, job_nos: list[str]) -> list[dict[str, Any]]:
    by_no = {normalize_job_no(row.get("Job No.") or ""): row for row in load_rows(tracker_path)}
    found: list[dict[str, Any]] = []
    missing: list[str] = []
    for raw in job_nos:
        key = normalize_job_no(raw)
        row = by_no.get(key)
        if row is None:
            missing.append(str(raw))
        else:
            found.append(row)
    if missing:
        raise KeyError("Job No. not found in the tracker: " + ", ".join(missing))
    return found


def format_pick_confirmation(
    rows: list[dict[str, Any]],
    language: str = "zh",
    *,
    indexes: list[str] | None = None,
    writing_job_no: str | None = None,
) -> str:
    if not rows:
        raise ValueError("No jobs to confirm")
    lang = language_code(language)
    labels = list(indexes) if indexes else [str(row.get("Job No.") or "") for row in rows]
    joined = join_labels(labels, lang)
    if lang == "zh":
        verb = "可以申请" if len(rows) == 1 else "都可以申请"
        header = f"好，{joined} {verb}。现在开始准备需要的文件。"
    else:
        header = (
            f"OK, {joined} can be applied for. "
            "I will start preparing the required files now."
        )

    writing = normalize_job_no(writing_job_no or (rows[0].get("Job No.") or ""))
    lines = [header]
    writing_row = next(
        (row for row in rows if normalize_job_no(row.get("Job No.") or "") == writing),
        rows[0],
    )
    no = str(writing_row.get("Job No.") or "").strip()
    company = short_company_name(str(writing_row.get("Company") or "").strip())
    if lang == "zh":
        lines.append(f"先写第 1 份：{no} {company}。")
    else:
        lines.append(f"Start with the first one: {no} {company}.")
    return "\n\n".join(lines)


def queue_waiting_jobs(
    pending_path: Path,
    rows: list[dict[str, Any]],
    writing_job_no: str,
    language: str = "zh",
) -> list[str]:
    """Write pending items for picked jobs that are not the one being written."""
    writing = normalize_job_no(writing_job_no)
    writing_row = next(
        (row for row in rows if normalize_job_no(row.get("Job No.") or "") == writing),
        None,
    )
    writing_label = ""
    writing_stored = writing
    if writing_row is not None:
        writing_stored = str(writing_row.get("Job No.") or writing).strip()
        writing_label = f"{writing_stored} {short_company_name(str(writing_row.get('Company') or ''))}".strip()
    existing = item_for_job(pending_path, writing_stored) or item_for_job(pending_path, writing)
    if existing:
        clear_item(pending_path, existing["id"], result="drafting")

    ids: list[str] = []
    lang = language_code(language)
    for row in rows:
        job_no = str(row.get("Job No.") or "").strip()
        if not job_no or normalize_job_no(job_no) == writing:
            continue
        if item_for_job(pending_path, job_no):
            continue
        company = short_company_name(str(row.get("Company") or "").strip())
        if lang == "zh":
            ask = f"排队等候：先写完 {writing_label} 的材料后，再写 {job_no} {company} 的 Cover Letter。"
        else:
            ask = (
                f"Queued: write the materials for {writing_label} first, "
                f"then draft the Cover Letter for {job_no} {company}."
            )
        ids.append(add_item(pending_path, ask=ask, job_no=job_no, status=row.get("Status") or Status.PICKED.value))
    return ids


def confirm_picks(
    tracker_path: Path,
    job_nos: list[str],
    pending_path: Path | None = None,
    language: str = "zh",
    *,
    indexes: list[str] | None = None,
    writing_job_no: str | None = None,
    start_writing: bool = True,
) -> str:
    """Set the first job to Drafting, queue the rest in Pending.md, and return the user text."""
    if not job_nos:
        raise ValueError("No jobs to confirm")
    writing = normalize_job_no(writing_job_no or job_nos[0])
    # Resolve the canonical Job No. from the tracker before updating status.
    preview = rows_for_jobs(tracker_path, job_nos)
    writing_canonical = next(
        str(row.get("Job No.") or writing)
        for row in preview
        if normalize_job_no(row.get("Job No.") or "") == writing
    )
    if start_writing:
        current = next(
            str(row.get("Status") or "")
            for row in preview
            if normalize_job_no(row.get("Job No.") or "") == writing
        )
        if not current or Status.parse(current) == Status.PICKED:
            set_status(tracker_path, writing_canonical, {"Status": Status.DRAFTING.value})
    rows = rows_for_jobs(tracker_path, job_nos)
    if pending_path is not None:
        queue_waiting_jobs(pending_path, rows, writing_canonical, language)
    return format_pick_confirmation(rows, language, indexes=indexes, writing_job_no=writing_canonical)
