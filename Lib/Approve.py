"""After the user signs off a Cover Letter (定稿), set Approved and print the next step."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from Lib.Configutil import language_code
from Lib.Paths import job_folder
from Lib.Pick import normalize_job_no, queue_waiting_jobs, rows_for_jobs
from Lib.Status import Status
from Lib.Textutil import short_company_name
from Lib.Tracker import load_rows, set_status
from Lib.WritingMemory import record_approved_outline


def job_label(row: dict[str, Any]) -> str:
    no = str(row.get("Job No.") or "").strip()
    company = short_company_name(str(row.get("Company") or "").strip())
    return f"{no} {company}".strip()


def queued_for_writing(rows: list[dict[str, Any]], approved_job_no: str) -> list[dict[str, Any]]:
    approved = normalize_job_no(approved_job_no)
    waiting: list[dict[str, Any]] = []
    for row in rows:
        status = str(row.get("Status") or "").strip()
        if not status:
            continue
        if Status.parse(status) != Status.PICKED:
            continue
        if normalize_job_no(row.get("Job No.") or "") == approved:
            continue
        waiting.append(row)
    waiting.sort(key=lambda row: normalize_job_no(row.get("Job No.") or ""))
    return waiting


def format_after_approval(
    approved: dict[str, Any],
    queued: list[dict[str, Any]],
    language: str = "zh",
) -> str:
    lang = language_code(language)
    label = job_label(approved)
    method = str(approved.get("Application Method") or "").strip()
    platform = str(approved.get("Platform") or "").strip()
    if lang == "zh":
        route = method
        if platform:
            route = f"{method}，{platform}" if method else platform
        lines = [
            f"{label} 的 Cover Letter 已定稿。",
            f"接下来你可以：",
        ]
        apply_line = f"1. 开始填 {label} 的申请"
        if route:
            apply_line += f"（途径：{route}；填写时不会提交）"
        else:
            apply_line += "（填写时不会提交）"
        lines.append(apply_line)
        if queued:
            nxt = job_label(queued[0])
            lines.append(f"2. 先写下一份：{nxt}")
            others = [job_label(row) for row in queued[1:]]
            if others:
                if len(others) == 1:
                    lines.append(f"还在排队写材料的还有 {others[0]}。")
                else:
                    lines.append("还在排队写材料的还有：" + "、".join(others) + "。")
        lines.append("请选 1 或 2。" if queued else "要现在开始填申请吗？")
        return "\n\n".join(lines)

    route = method
    if platform:
        route = f"{method}, {platform}" if method else platform
    lines = [
        f"The Cover Letter for {label} is finalized.",
        "You can now:",
    ]
    apply_line = f"1. Start filling the application for {label}"
    if route:
        apply_line += f" (method: {route}; it will not be submitted)"
    else:
        apply_line += " (it will not be submitted)"
    lines.append(apply_line)
    if queued:
        nxt = job_label(queued[0])
        lines.append(f"2. Write the next letter first: {nxt}")
        others = [job_label(row) for row in queued[1:]]
        if len(others) == 1:
            lines.append(f"{others[0]} is still queued for writing.")
        elif others:
            lines.append("Still queued for writing: " + ", ".join(others) + ".")
        lines.append("Please choose 1 or 2.")
    else:
        lines.append("Would you like to start filling the application now?")
    return "\n\n".join(lines)


def approve_letter(
    tracker_path: Path,
    job_no: str,
    language: str = "zh",
    pending_path: Path | None = None,
) -> str:
    """Set Status=Approved and return the user-facing next-step message."""
    approved_rows = rows_for_jobs(tracker_path, [job_no])
    canonical = str(approved_rows[0].get("Job No.") or job_no).strip()
    set_status(tracker_path, canonical, {"Status": Status.APPROVED.value})
    rows = load_rows(tracker_path)
    approved = next(
        row for row in rows if normalize_job_no(row.get("Job No.") or "") == normalize_job_no(canonical)
    )
    queued = queued_for_writing(rows, canonical)
    if pending_path is not None:
        queue_waiting_jobs(pending_path, [approved, *queued], canonical, language)
    # Auto-save finalized Cover Letter skills and CV summary into Writing Bank.json if Outline.json exists.
    root = tracker_path.parent.parent if tracker_path.parent.name.casefold() == "data" else None
    if root is not None:
        company = str(approved.get("Company") or "").strip()
        folder = job_folder(root, canonical, company)
        outline_file = next(
            (p for name in ("Outline.json", "outline.json") if (p := folder / name).is_file()),
            None,
        )
        if outline_file is not None:
            try:
                outline_data = json.loads(outline_file.read_text(encoding="utf-8"))
                if isinstance(outline_data, dict):
                    record_approved_outline(root, outline_data, job_no=canonical, company=company)
            except (OSError, json.JSONDecodeError):
                pass
    return format_after_approval(approved, queued, language)
