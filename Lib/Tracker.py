"""Read and update Data/Tracker.xlsx (bilingual headers, no Status col in Excel; internal state in Job State.json)."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook as NewWorkbook
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.workbook import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from Lib.Status import Status
from Lib.Textutil import display_width, job_id_from_url, short_company_name

# Row-2 headers (35 columns, A–AI). Repeated names belong to Contact 1 / Contact 2.
HEADERS_EN = [
    "Job No.",
    "Applied",
    "Contacted",
    "Replied",
    "Company",
    "Job Title",
    "Platform",
    "Application Method",
    "Existing Materials",
    "Required Materials",
    "Applied Date",
    "Website",
    "LinkedIn",
    "Company Size",
    "Address",
    "Main Business",
    "Contact 1",
    "Title",
    "Website",
    "LinkedIn",
    "Email",
    "Contact Date",
    "Contact Method",
    "Reply Date",
    "Replied",
    "Contact 2",
    "Title",
    "Website",
    "LinkedIn",
    "Email",
    "Contact Date",
    "Contact Method",
    "Reply Date",
    "Replied",
    "Notes",
]

HEADERS_ZH = [
    "编号",
    "投递",
    "联系",
    "回复",
    "公司",
    "职位",
    "平台",
    "申请方式",
    "已有材料",
    "所需材料",
    "投递日期",
    "官网",
    "LinkedIn",
    "规模",
    "地址",
    "主要业务",
    "联系人1",
    "职位",
    "官网",
    "LinkedIn",
    "邮箱",
    "联系日期",
    "联系方式",
    "回复日期",
    "回复",
    "联系人2",
    "职位",
    "官网",
    "LinkedIn",
    "邮箱",
    "联系日期",
    "联系方式",
    "回复日期",
    "回复",
    "备注",
]

HEADERS = HEADERS_EN

APPLICATION_METHODS = ("Platform", "Official Website", "Email")
_METHOD_TO_ZH = {
    "Platform": "直接申请",
    "Official Website": "官网申请",
    "Email": "邮件",
}

COMPANY_SIZE_BANDS = ("1~10", "10~50", "50~200", "200~500", "500~1000", "1000+")

HEADER_ROW = 2
DATA_START_ROW = 3
FREEZE_PANES = "F3"
DEFAULT_ROW_HEIGHT = 22.0

HEADER_FILL = PatternFill("solid", fgColor="FF1F4E78")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF", size=11)
DATA_FONT = Font(name="Arial", size=10.5, color="000000")
LINK_FONT = Font(name="Arial", size=10.5, color="0563C1", underline="single")
A1_FONT = Font(name="Arial", size=10, italic=True, color="000000")

YES_FILL = PatternFill("solid", fgColor="FFE2EFDA")
YES_FONT = Font(name="Arial", size=10.5, bold=True, color="FF375623")
NO_FILL = PatternFill("solid", fgColor="FFFCE4D6")
NO_FONT = Font(name="Arial", size=10.5, bold=True, color="FF843C0C")
THIN = Border(
    left=Side(style="thin", color="FFBDD7EE"),
    right=Side(style="thin", color="FFBDD7EE"),
    top=Side(style="thin", color="FFBDD7EE"),
    bottom=Side(style="thin", color="FFBDD7EE"),
)

YES_NO_HEADERS = {"Applied", "Contacted", "Replied"}
LINK_LABELS = {"Website": "Website", "LinkedIn": "LinkedIn"}
AUTOFIT_MIN = 8
AUTOFIT_MAX = 48


def state_path(tracker_path: Path) -> Path:
    """Return the companion Job State.json path next to Tracker.xlsx."""
    return Path(tracker_path).parent / "Job State.json"


def _load_state(tracker_path: Path) -> dict[str, Any]:
    path = state_path(tracker_path)
    if not path.is_file():
        return {"jobs": {}, "skipped": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"jobs": {}, "skipped": []}
    if not isinstance(data, dict):
        return {"jobs": {}, "skipped": []}
    jobs = data.get("jobs")
    skipped = data.get("skipped")
    return {
        "jobs": dict(jobs) if isinstance(jobs, dict) else {},
        "skipped": list(skipped) if isinstance(skipped, list) else [],
    }


def _save_state(tracker_path: Path, state: dict[str, Any]) -> None:
    path = state_path(tracker_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_skipped_jobs(tracker_path: Path) -> list[dict[str, Any]]:
    """Return all skipped job records stored in Job State.json."""
    return _load_state(tracker_path).get("skipped", [])


def parse_application_method(value: str) -> str:
    """Return a canonical Application Method, or raise ValueError."""
    text = str(value).strip()
    aliases = {
        "platform": "Platform",
        "直接申请": "Platform",
        "official website": "Official Website",
        "official site": "Official Website",
        "website": "Official Website",
        "官网": "Official Website",
        "官网申请": "Official Website",
        "官网注册": "Official Website",
        "email": "Email",
        "e-mail": "Email",
        "e mail": "Email",
        "邮件": "Email",
    }
    if text in APPLICATION_METHODS:
        return text
    mapped = aliases.get(text.lower()) or aliases.get(text)
    if mapped:
        return mapped
    raise ValueError(
        "Application Method must be Platform, Official Website, or Email, "
        f"got {value!r}"
    )


def parse_company_size(value: Any) -> str:
    """Normalize company size to standard bands (1~10, 10~50, 50~200, 200~500, 500~1000, 1000+)."""
    text = str(value).strip()
    if not text:
        return ""
    cleaned = re.sub(r"\s*[-–—~]\s*", "~", text.replace(",", ""))
    if cleaned in COMPANY_SIZE_BANDS:
        return cleaned
    if re.fullmatch(r"\d+~\d+", cleaned) or re.fullmatch(r"\d+\+", cleaned):
        return cleaned
    try:
        count = int(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"Company Size must be a standard range (e.g. 50~200, 1000+) or whole number, got {value!r}"
        ) from exc
    if count <= 10:
        return "1~10"
    if count <= 50:
        return "10~50"
    if count <= 200:
        return "50~200"
    if count <= 500:
        return "200~500"
    if count <= 1000:
        return "500~1000"
    return "1000+"


def init_tracker(tracker_path: Path, language: str = "zh") -> Path:
    """Create a fresh, clean 35-column Tracker.xlsx in Chinese or English."""
    path = Path(tracker_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lang = "zh" if str(language).strip().lower().startswith("zh") else "en"
    headers = HEADERS_ZH if lang == "zh" else HEADERS_EN

    wb = NewWorkbook()
    ws = wb.active
    ws.title = "Applications"
    for idx, h in enumerate(headers, start=1):
        cell = ws.cell(HEADER_ROW, idx, h)
        _style_header_cell(cell)
    _finish(wb, ws, path)
    return path


def backup(tracker_path: Path, backup_dir: Path | None = None) -> Path:
    tracker_path = Path(tracker_path)
    if not tracker_path.is_file():
        raise FileNotFoundError(tracker_path)
    stamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    dest_dir = Path(backup_dir) if backup_dir else tracker_path.parent / "Backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"tracker-{stamp}.xlsx"
    shutil.copy2(tracker_path, dest)
    return dest


def _extract_job_url(fields: dict[str, Any]) -> str:
    for key in ("Job URL", "job_url", "Job Link", "job_link", "url", "link"):
        val = fields.get(key)
        if val and str(val).strip().lower().startswith(("http://", "https://")):
            return str(val).strip()
    return ""


def _normalize_input_fields(fields: dict[str, Any]) -> dict[str, Any]:
    """Map Chinese header aliases or lowercase variants onto canonical English field keys."""
    payload = dict(fields)
    zh_top_map = {
        "编号": "Job No.",
        "投递": "Applied",
        "联系": "Contacted",
        "回复": "Replied",
        "公司": "Company",
        "职位": "Job Title",
        "平台": "Platform",
        "申请方式": "Application Method",
        "已有材料": "Existing Materials",
        "所需材料": "Required Materials",
        "投递日期": "Applied Date",
        "官网": "Website",
        "规模": "Company Size",
        "地址": "Address",
        "主要业务": "Main Business",
        "联系人1": "Contact 1",
        "联系人2": "Contact 2",
        "备注": "Notes",
    }
    for zh_key, en_key in zh_top_map.items():
        if zh_key in payload and en_key not in payload:
            payload[en_key] = payload[zh_key]
    if "Status" not in payload and "status" in payload:
        payload["Status"] = payload.pop("status")
    return payload


def add_row(tracker_path: Path, fields: dict[str, Any]) -> str:
    """Append a job row. Assigns the next Job No. if not given. Returns the Job No."""
    wb, ws = _open(tracker_path)
    _ensure_schema(ws, tracker_path)
    lang = _detect_language(ws)

    job_no = str(fields.get("Job No.") or fields.get("job_no") or fields.get("编号") or "").strip()
    if not job_no:
        job_no = next_job_no(ws)

    payload = _normalize_input_fields(fields)
    payload["Job No."] = job_no
    if payload.get("Status"):
        payload["Status"] = Status.parse(payload["Status"]).value
    else:
        payload["Status"] = Status.FOUND.value

    _sync_flags_from_status(payload)
    payload.setdefault("Applied", "No")
    payload.setdefault("Contacted", "No")
    payload.setdefault("Replied", "No")

    job_url = _extract_job_url(payload)
    row = _next_empty_row(ws)
    for index, header in enumerate(HEADERS_EN, start=1):
        value = _field(payload, header, index)
        _write_cell(ws, row, index, value, header, lang=lang, job_url=job_url if header == "Job Title" else "")

    state = _load_state(tracker_path)
    entry = dict(state["jobs"].get(job_no) or {})
    entry["status"] = payload["Status"]
    if job_url:
        entry["job_url"] = job_url
    state["jobs"][job_no] = entry
    _save_state(tracker_path, state)

    _finish(wb, ws, tracker_path)
    return job_no


def set_status(tracker_path: Path, job_no: str, fields: dict[str, Any]) -> None:
    """Update status (in Job State.json) and any columns for an existing Job No."""
    wb, ws = _open(tracker_path)
    _ensure_schema(ws, tracker_path)
    lang = _detect_language(ws)
    row = _find_row(ws, job_no)

    payload = _normalize_input_fields(fields)
    if "Status" in payload and payload["Status"] is not None:
        payload["Status"] = Status.parse(payload["Status"]).value
        _sync_flags_from_status(payload)

    job_url = _extract_job_url(payload)
    for index, header in enumerate(HEADERS_EN, start=1):
        if _has_field(payload, header, index):
            _write_cell(
                ws,
                row,
                index,
                _field(payload, header, index),
                header,
                lang=lang,
                job_url=job_url if header == "Job Title" else "",
            )
        elif header == "Job Title" and job_url:
            cell = ws.cell(row, index)
            cell.hyperlink = job_url
            cell.style = "Hyperlink"
            cell.font = LINK_FONT
            cell.alignment = Alignment(wrap_text=False, vertical="center")
            cell.border = THIN

    if "Status" in payload or job_url:
        state = _load_state(tracker_path)
        entry = dict(state["jobs"].get(job_no) or {})
        if "Status" in payload and payload["Status"]:
            entry["status"] = payload["Status"]
        if job_url:
            entry["job_url"] = job_url
        state["jobs"][job_no] = entry
        _save_state(tracker_path, state)

    _finish(wb, ws, tracker_path)


def skip_job(tracker_path: Path, job_no: str, reason: str = "") -> dict[str, Any]:
    """Delete an unapplied row so its Job No. is released, and record it in skipped list."""
    wb, ws = _open(tracker_path)
    _ensure_schema(ws, tracker_path)
    row = _find_row(ws, job_no)
    applied_val = _cell_text(ws.cell(row, HEADERS_EN.index("Applied") + 1).value)
    if _is_yes(applied_val):
        wb.close()
        raise ValueError(f"Cannot skip already-applied job {job_no!r}")

    company = _cell_text(ws.cell(row, HEADERS_EN.index("Company") + 1).value)
    title_cell = ws.cell(row, HEADERS_EN.index("Job Title") + 1)
    title = _cell_text(title_cell.value)
    link = str(title_cell.hyperlink.target).strip() if title_cell.hyperlink else ""

    state = _load_state(tracker_path)
    if not link:
        link = str((state["jobs"].get(job_no) or {}).get("job_url") or "")
    state["jobs"].pop(job_no, None)
    state["skipped"].append({
        "job_no": job_no,
        "company": company,
        "title": title,
        "link": link,
        "job_id": job_id_from_url(link) if link else "",
        "date": datetime.now().astimezone().strftime("%Y-%m-%d"),
        "reason": reason,
    })
    _save_state(tracker_path, state)

    _delete_rows_with_hyperlinks(ws, row, 1)
    _finish(wb, ws, tracker_path)
    return {"ok": True, "skipped_job_no": job_no, "company": company, "title": title}


def load_rows(tracker_path: Path) -> list[dict[str, Any]]:
    wb, ws = _open(tracker_path)
    changed = _ensure_schema(ws, tracker_path)
    if changed:
        _finish(wb, ws, tracker_path)
        wb, ws = _open(tracker_path)
    state = _load_state(tracker_path)
    rows = [_row_as_dict(ws, row, state) for row in range(DATA_START_ROW, ws.max_row + 1)]
    wb.close()
    return [row for row in rows if row.get("Job No.")]


def next_job_no(ws_or_path: Worksheet | Path) -> str:
    if isinstance(ws_or_path, Path):
        wb, ws = _open(ws_or_path)
        try:
            return _next_job_no(ws)
        finally:
            wb.close()
    return _next_job_no(ws_or_path)


def autofit_columns(tracker_path: Path) -> None:
    wb, ws = _open(tracker_path)
    _ensure_schema(ws, tracker_path)
    _autofit(ws)
    wb.save(tracker_path)
    wb.close()


def apply_colors(tracker_path: Path) -> None:
    wb, ws = _open(tracker_path)
    _ensure_schema(ws, tracker_path)
    _apply_colors(ws)
    wb.save(tracker_path)
    wb.close()


def set_single_line_heights(tracker_path: Path, height: float = DEFAULT_ROW_HEIGHT) -> None:
    wb, ws = _open(tracker_path)
    _ensure_schema(ws, tracker_path)
    _set_row_heights(ws, height)
    wb.save(tracker_path)
    wb.close()


def ensure_schema(tracker_path: Path) -> bool:
    """Migrate older workbooks (remove Status / Contact 3, fix filter). Returns True if changed."""
    wb, ws = _open(tracker_path)
    changed = _ensure_schema(ws, tracker_path)
    if changed:
        _finish(wb, ws, tracker_path)
    else:
        wb.close()
    return changed


def _open(tracker_path: Path) -> tuple[Workbook, Worksheet]:
    path = Path(tracker_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    wb = load_workbook(path)
    return wb, wb.active


def _detect_language(ws: Worksheet) -> str:
    first = _cell_text(ws.cell(HEADER_ROW, 1).value)
    return "zh" if first == "编号" else "en"


def _snapshot_hyperlinks(ws: Worksheet) -> dict[tuple[int, int], str]:
    """Capture all hyperlink targets by (row, col) and clear them before structural row/col deletes."""
    saved: dict[tuple[int, int], str] = {}
    for r in range(1, ws.max_row + 1):
        for c in range(1, ws.max_column + 1):
            cell = ws.cell(r, c)
            if cell.hyperlink is not None and cell.hyperlink.target:
                saved[(r, c)] = str(cell.hyperlink.target)
                cell.hyperlink = None
    ws._hyperlinks.clear()
    return saved


def _restore_hyperlinks(ws: Worksheet, mapping: dict[tuple[int, int], str]) -> None:
    for (r, c), target in mapping.items():
        if r >= 1 and c >= 1:
            cell = ws.cell(r, c)
            cell.hyperlink = target
            cell.font = LINK_FONT


def _delete_rows_with_hyperlinks(ws: Worksheet, idx: int, amount: int = 1) -> None:
    saved = _snapshot_hyperlinks(ws)
    ws.delete_rows(idx, amount)
    shifted: dict[tuple[int, int], str] = {}
    for (r, c), target in saved.items():
        if idx <= r < idx + amount:
            continue
        new_r = r - amount if r >= idx + amount else r
        shifted[(new_r, c)] = target
    _restore_hyperlinks(ws, shifted)


def _delete_cols_with_hyperlinks(ws: Worksheet, idx: int, amount: int = 1) -> None:
    saved = _snapshot_hyperlinks(ws)
    ws.delete_cols(idx, amount)
    shifted: dict[tuple[int, int], str] = {}
    for (r, c), target in saved.items():
        if idx <= c < idx + amount:
            continue
        new_c = c - amount if c >= idx + amount else c
        shifted[(r, new_c)] = target
    _restore_hyperlinks(ws, shifted)


def _repair_job_title_hyperlinks(ws: Worksheet, tracker_path: Path | None) -> bool:
    """Recover missing Job Title hyperlinks from Job State.json or stranded URL-only rows."""
    changed = False
    state = _load_state(tracker_path) if tracker_path is not None else {"jobs": {}, "skipped": []}
    title_col = HEADERS_EN.index("Job Title") + 1

    for row in range(DATA_START_ROW, ws.max_row + 1):
        job_no = _cell_text(ws.cell(row, 1).value)
        if not job_no:
            continue
        title_cell = ws.cell(row, title_col)
        if title_cell.hyperlink is not None:
            continue
        url = str((state.get("jobs") or {}).get(job_no, {}).get("job_url") or "").strip()
        if not url and row + 1 <= ws.max_row and not _cell_text(ws.cell(row + 1, 1).value):
            next_cell = ws.cell(row + 1, title_col)
            cand = str(next_cell.hyperlink.target).strip() if next_cell.hyperlink else _cell_text(next_cell.value)
            if cand.lower().startswith(("http://", "https://")):
                url = cand
        if url:
            title_cell.hyperlink = url
            title_cell.style = "Hyperlink"
            title_cell.font = LINK_FONT
            title_cell.alignment = Alignment(wrap_text=False, vertical="center")
            title_cell.border = THIN
            changed = True

    orphan_rows: list[int] = []
    for row in range(DATA_START_ROW, ws.max_row + 1):
        if _cell_text(ws.cell(row, 1).value):
            continue
        vals: list[str] = []
        for col in range(1, ws.max_column + 1):
            c = ws.cell(row, col)
            txt = _cell_text(c.value)
            if txt:
                vals.append(txt)
            elif c.hyperlink is not None and c.hyperlink.target:
                vals.append(str(c.hyperlink.target).strip())
        if vals and all(v.lower().startswith(("http://", "https://")) for v in vals):
            orphan_rows.append(row)

    for row in reversed(orphan_rows):
        _delete_rows_with_hyperlinks(ws, row, 1)
        changed = True
    return changed


def _ensure_schema(ws: Worksheet, tracker_path: Path | None = None) -> bool:
    """Guarantee clean 35-col schema (no Status col in Excel, no Contact 3 group)."""
    current = [_cell_text(ws.cell(HEADER_ROW, col).value) for col in range(1, ws.max_column + 1)]
    while current and current[-1] == "":
        current.pop()

    lang = _detect_language(ws)
    target_headers = HEADERS_ZH if lang == "zh" else HEADERS_EN
    changed = False

    # Legacy 36-col workbook: Job No. then Status in col 2 -> migrate Status into Job State.json & delete col 2.
    if len(current) >= 2 and current[1] in {"Status", "状态"}:
        if tracker_path is not None:
            state = _load_state(tracker_path)
            for row in range(DATA_START_ROW, ws.max_row + 1):
                jno = _cell_text(ws.cell(row, 1).value)
                st_val = _cell_text(ws.cell(row, 2).value)
                if jno and st_val:
                    entry = dict(state["jobs"].get(jno) or {})
                    entry.setdefault("status", st_val)
                    state["jobs"][jno] = entry
            _save_state(tracker_path, state)
        _delete_cols_with_hyperlinks(ws, 2, 1)
        changed = True
        current = [_cell_text(ws.cell(HEADER_ROW, col).value) for col in range(1, ws.max_column + 1)]
        while current and current[-1] == "":
            current.pop()

    for c3_name in ("Contact 3", "联系人3"):
        if c3_name in current:
            start = current.index(c3_name) + 1
            _delete_cols_with_hyperlinks(ws, start, 9)
            changed = True
            current = [_cell_text(ws.cell(HEADER_ROW, col).value) for col in range(1, ws.max_column + 1)]
            while current and current[-1] == "":
                current.pop()

    if current != target_headers:
        for index, header in enumerate(target_headers, start=1):
            cell = ws.cell(HEADER_ROW, index)
            if _cell_text(cell.value) != header:
                cell.value = header
            _style_header_cell(cell)
        changed = True

    if _repair_job_title_hyperlinks(ws, tracker_path):
        changed = True

    if ws.freeze_panes != FREEZE_PANES:
        ws.freeze_panes = FREEZE_PANES
        changed = True

    expected_filter = f"A{HEADER_ROW}:{get_column_letter(len(HEADERS_EN))}{max(ws.max_row, HEADER_ROW)}"
    if ws.auto_filter.ref != expected_filter:
        ws.auto_filter.ref = expected_filter
        changed = True

    return changed


def _infer_status(applied: str, contacted: str, replied: str) -> Status:
    if _is_yes(replied):
        return Status.REPLIED
    if _is_yes(contacted):
        return Status.CONTACTED
    if _is_yes(applied):
        return Status.APPLIED
    if _is_no(applied):
        return Status.REJECTED
    return Status.FOUND


def _sync_flags_from_status(payload: dict[str, Any]) -> None:
    """Keep Applied / Contacted / Replied in sync when Status is set, unless already given."""
    if "Status" not in payload:
        return
    status = Status.parse(payload["Status"])
    if "Applied" not in payload:
        if status in {Status.REJECTED, Status.SKIPPED}:
            payload["Applied"] = "No"
        elif status in {
            Status.APPLIED,
            Status.OUTREACH_DRAFTED,
            Status.CONTACTED,
            Status.REPLIED,
        }:
            payload["Applied"] = "Yes"
        else:
            payload.setdefault("Applied", "No")
    if "Contacted" not in payload:
        if status in {Status.CONTACTED, Status.REPLIED}:
            payload["Contacted"] = "Yes"
        else:
            payload.setdefault("Contacted", "No")
    if "Replied" not in payload:
        if status is Status.REPLIED:
            payload["Replied"] = "Yes"
        else:
            payload.setdefault("Replied", "No")
    if status is Status.APPLIED and "Applied Date" not in payload:
        payload["Applied Date"] = datetime.now().astimezone().strftime("%Y-%m-%d")


def _next_job_no(ws: Worksheet) -> str:
    highest = 0
    for row in range(DATA_START_ROW, ws.max_row + 1):
        raw = _cell_text(ws.cell(row, 1).value)
        digits = "".join(ch for ch in raw if ch.isdigit())
        if digits:
            highest = max(highest, int(digits))
    return f"{highest + 1:03d}"


def _next_empty_row(ws: Worksheet) -> int:
    row = DATA_START_ROW
    while _cell_text(ws.cell(row, 1).value):
        row += 1
    return row


def _find_row(ws: Worksheet, job_no: str) -> int:
    target = str(job_no).strip()
    for row in range(DATA_START_ROW, ws.max_row + 1):
        if _cell_text(ws.cell(row, 1).value) == target:
            return row
    raise KeyError(f"Job No. {target!r} not found in the tracker")


def _row_as_dict(ws: Worksheet, row: int, state: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    seen: dict[str, int] = {}
    for index, header in enumerate(HEADERS_EN, start=1):
        key = header
        if header in seen or (
            header in {"Title", "Email", "Contact Date", "Contact Method", "Reply Date"} and index > 16
        ):
            key = _qualified_header(index, header)
        seen[header] = seen.get(header, 0) + 1
        cell = ws.cell(row, index)
        val = cell.value
        if header == "Application Method" and val:
            try:
                val = parse_application_method(str(val))
            except ValueError:
                pass
        data[key] = val
        data[f"col_{index}"] = val

    for index, header in enumerate(HEADERS_EN, start=1):
        data.setdefault(header, data.get(f"col_{index}"))

    job_no = _cell_text(data.get("Job No."))
    title_cell = ws.cell(row, HEADERS_EN.index("Job Title") + 1)
    title_url = str(title_cell.hyperlink.target).strip() if title_cell.hyperlink else ""
    job_state = (state.get("jobs") or {}).get(job_no) or {}
    if not title_url:
        title_url = str(job_state.get("job_url") or "")
    data["Job URL"] = title_url

    stored_status = str(job_state.get("status") or "").strip()
    if stored_status:
        try:
            data["Status"] = Status.parse(stored_status).value
        except ValueError:
            data["Status"] = stored_status
    else:
        data["Status"] = _infer_status(
            _cell_text(data.get("Applied")),
            _cell_text(data.get("Contacted")),
            _cell_text(data.get("Replied")),
        ).value
    return data


def _qualified_header(index: int, header: str) -> str:
    # 35-col layout: Contact 1 is 17–25, Contact 2 is 26–34, company Website/LinkedIn at 12–13.
    if 17 <= index <= 25:
        return f"Contact 1 {header}" if header != "Contact 1" else header
    if 26 <= index <= 34:
        return f"Contact 2 {header}" if header != "Contact 2" else header
    return header


def _field(payload: dict[str, Any], header: str, index: int) -> Any:
    qualified = _qualified_header(index, header)
    if qualified != header:
        if qualified in payload:
            return payload[qualified]
        if f"col_{index}" in payload:
            return payload[f"col_{index}"]
        return None
    for key in (header, header.lower(), header.replace(" ", "_").lower(), f"col_{index}"):
        if key in payload:
            return payload[key]
    return payload.get(header, None)


def _has_field(payload: dict[str, Any], header: str, index: int) -> bool:
    qualified = _qualified_header(index, header)
    if qualified != header:
        return qualified in payload or f"col_{index}" in payload
    for key in (header, header.lower(), header.replace(" ", "_").lower(), f"col_{index}"):
        if key in payload:
            return True
    return False


def _write_cell(
    ws: Worksheet,
    row: int,
    index: int,
    value: Any,
    header: str,
    *,
    lang: str = "en",
    job_url: str = "",
) -> None:
    cell = ws.cell(row, index)
    if header == "Job No.":
        cell.number_format = "@"
    if header == "Company Size" and value not in (None, ""):
        value = parse_company_size(value)
    if header in YES_NO_HEADERS and value not in (None, ""):
        text = str(value).strip()
        if text.lower() in {"yes", "y", "true", "1"}:
            value = "Yes"
        elif text.lower() in {"no", "n", "false", "0"}:
            value = "No"
        elif text not in {"Yes", "No"}:
            raise ValueError(f"{header} must be Yes or No, got {value!r}")
    if header == "Application Method" and value not in (None, ""):
        canonical_method = parse_application_method(value)
        value = _METHOD_TO_ZH.get(canonical_method, canonical_method) if lang == "zh" else canonical_method
    if header == "Company" and value not in (None, ""):
        value = short_company_name(str(value)) or str(value).strip()

    if header == "Job Title":
        cell.value = value
        if job_url:
            cell.hyperlink = job_url
            cell.style = "Hyperlink"
            cell.font = LINK_FONT
        else:
            cell.font = LINK_FONT if cell.hyperlink else DATA_FONT
        cell.alignment = Alignment(wrap_text=False, vertical="center")
        cell.border = THIN
        return

    if header in LINK_LABELS and value not in (None, ""):
        text = str(value).strip()
        if text.lower().startswith(("http://", "https://")):
            label = "官网" if (lang == "zh" and header == "Website") else LINK_LABELS[header]
            cell.value = label
            cell.hyperlink = text
            cell.style = "Hyperlink"
            cell.font = LINK_FONT
            cell.alignment = Alignment(wrap_text=False, vertical="center")
            cell.border = THIN
            return

    cell.value = value
    cell.font = DATA_FONT
    cell.alignment = Alignment(wrap_text=False, vertical="center")
    cell.border = THIN


def _style_header_cell(cell: Any) -> None:
    cell.font = HEADER_FONT
    cell.fill = HEADER_FILL
    cell.alignment = Alignment(wrap_text=False, vertical="center", horizontal="center")
    cell.border = THIN


def _apply_colors(ws: Worksheet) -> None:
    yes_no_cols = [i for i, header in enumerate(HEADERS_EN, start=1) if header in YES_NO_HEADERS]
    title_col = HEADERS_EN.index("Job Title") + 1
    for row in range(DATA_START_ROW, ws.max_row + 1):
        if not _cell_text(ws.cell(row, 1).value):
            continue
        ws.cell(row, 1).number_format = "@"
        title_cell = ws.cell(row, title_col)
        if title_cell.hyperlink:
            title_cell.font = LINK_FONT
        for col in yes_no_cols:
            cell = ws.cell(row, col)
            text = _cell_text(cell.value)
            if _is_yes(text):
                cell.fill = YES_FILL
                cell.font = YES_FONT
            elif _is_no(text):
                cell.fill = NO_FILL
                cell.font = NO_FONT
            else:
                cell.fill = PatternFill(fill_type=None)
                cell.font = DATA_FONT


def _autofit(ws: Worksheet) -> None:
    lang = _detect_language(ws)
    headers = HEADERS_ZH if lang == "zh" else HEADERS_EN
    for col in range(1, len(HEADERS_EN) + 1):
        en_header = HEADERS_EN[col - 1]
        widths = [display_width(headers[col - 1])]
        for row in range(DATA_START_ROW, ws.max_row + 1):
            cell = ws.cell(row, col)
            value = cell.value
            if value is None:
                continue
            if en_header in LINK_LABELS and cell.hyperlink:
                label = "官网" if (lang == "zh" and en_header == "Website") else LINK_LABELS[en_header]
                widths.append(display_width(label))
            else:
                widths.append(display_width(value))
        width = max(widths) if widths else AUTOFIT_MIN
        width = min(max(width + 2, AUTOFIT_MIN), AUTOFIT_MAX)
        ws.column_dimensions[get_column_letter(col)].width = width


def _set_row_heights(ws: Worksheet, height: float) -> None:
    ws.row_dimensions[HEADER_ROW].height = height
    for row in range(DATA_START_ROW, max(ws.max_row, DATA_START_ROW) + 1):
        ws.row_dimensions[row].height = height
        for col in range(1, len(HEADERS_EN) + 1):
            cell = ws.cell(row, col)
            cell.alignment = Alignment(wrap_text=False, vertical="center")


def _stamp_last_updated(ws: Worksheet) -> None:
    now = datetime.now().astimezone()
    tz = now.tzname() or ""
    stamp = now.strftime("%Y-%m-%d %H:%M") + (f" {tz}" if tz else "")
    cell = ws.cell(1, 1, f"Last updated: {stamp}")
    cell.font = A1_FONT
    cell.alignment = Alignment(wrap_text=False, vertical="center")


def _finish(wb: Workbook, ws: Worksheet, tracker_path: Path) -> None:
    _stamp_last_updated(ws)
    _apply_colors(ws)
    _set_row_heights(ws, DEFAULT_ROW_HEIGHT)
    _autofit(ws)
    ws.freeze_panes = FREEZE_PANES
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(HEADERS_EN))}{max(ws.max_row, HEADER_ROW)}"
    wb.save(tracker_path)
    wb.close()


def _cell_text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _is_yes(value: str) -> bool:
    return value.strip().lower() in {"yes", "y", "true"}


def _is_no(value: str) -> bool:
    return value.strip().lower() in {"no", "n", "false"}
