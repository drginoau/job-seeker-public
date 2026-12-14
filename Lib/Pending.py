"""Data/Pending.md: items waiting for the user."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from Lib.Status import Status

_ITEM_RE = re.compile(r"^##\s+(P-\d+)\s*$")
_FIELD_RE = re.compile(r"^-\s+([^:：]+)[：:](?:\s*(.*))?$")


def load_pending(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    items: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    body: list[str] = []
    for line in text.splitlines():
        heading = _ITEM_RE.match(line)
        if heading:
            if current is not None:
                current["ask"] = current.get("ask") or "\n".join(body).strip()
                items.append(current)
            current = {"id": heading.group(1), "open": True}
            body = []
            continue
        if current is None:
            continue
        field = _FIELD_RE.match(line)
        if field:
            key = field.group(1).strip().lower().replace(" ", "_")
            value = (field.group(2) or "").strip()
            if key in {"status"} and value:
                try:
                    current["status"] = Status.parse(value).value
                except ValueError:
                    current["status"] = value
            elif key in {"open", "result"}:
                current["result"] = value
                current["open"] = value.lower() in {"", "open"}
            else:
                current[key] = value
        else:
            body.append(line)
    if current is not None:
        current["ask"] = current.get("ask") or "\n".join(body).strip()
        items.append(current)
    return items


def open_items(path: Path) -> list[dict[str, Any]]:
    return [item for item in load_pending(path) if item.get("open", True)]


def add_item(
    path: Path,
    ask: str,
    job_no: str = "",
    status: str | Status = "",
    when: datetime | None = None,
) -> str:
    items = load_pending(path)
    next_id = _next_id(items)
    stamp = (when or datetime.now().astimezone()).strftime("%Y-%m-%d %H:%M")
    status_value = Status.parse(status).value if status else ""
    block = [
        f"## {next_id}",
        f"- date: {stamp}",
        f"- job: {job_no}",
        f"- status: {status_value}",
        f"- result: open",
        f"- ask: {ask.strip()}",
        "",
    ]
    existing = path.read_text(encoding="utf-8") if path.is_file() else "# Pending\n\nItems waiting for the user.\n\n"
    if not existing.endswith("\n"):
        existing += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(existing + "\n".join(block), encoding="utf-8")
    return next_id


def clear_item(path: Path, item_id: str, result: str = "done") -> None:
    items = load_pending(path)
    found = False
    for item in items:
        if item["id"] == item_id:
            item["open"] = False
            item["result"] = result
            found = True
    if not found:
        raise KeyError(f"Pending item {item_id} not found")
    _write_all(path, items)


def _next_id(items: list[dict[str, Any]]) -> str:
    highest = 0
    for item in items:
        match = re.search(r"(\d+)", item["id"])
        if match:
            highest = max(highest, int(match.group(1)))
    return f"P-{highest + 1:03d}"


def _write_all(path: Path, items: list[dict[str, Any]]) -> None:
    lines = ["# Pending", "", "Items waiting for the user.", ""]
    for item in items:
        lines.append(f"## {item['id']}")
        lines.append(f"- date: {item.get('date', '')}")
        lines.append(f"- job: {item.get('job', '')}")
        lines.append(f"- status: {item.get('status', '')}")
        result = item.get("result") or ("open" if item.get("open", True) else "done")
        lines.append(f"- result: {result}")
        lines.append(f"- ask: {item.get('ask', '')}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def item_for_job(path: Path, job_no: str, *, open_only: bool = True) -> dict[str, Any] | None:
    target = str(job_no).strip()
    items = open_items(path) if open_only else load_pending(path)
    for item in items:
        if str(item.get("job") or "").strip() == target:
            return item
    return None

