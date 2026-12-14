"""Daily email scan window: previous local day, windows join end to end."""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


def local_zone(name: str | None = None) -> ZoneInfo:
    if name:
        return ZoneInfo(name)
    # System local zone. Cross-platform: datetime.now().astimezone().tzinfo.
    tz = datetime.now().astimezone().tzinfo
    if tz is None:
        return ZoneInfo("UTC")
    key = getattr(tz, "key", None)
    if key:
        return ZoneInfo(key)
    return ZoneInfo("UTC")


def previous_day_window(now: datetime | None = None, tz: ZoneInfo | None = None) -> tuple[datetime, datetime]:
    """Return [prev_day 00:00, prev_day 23:59:59.999999] in the local zone."""
    zone = tz or local_zone()
    current = (now or datetime.now(zone)).astimezone(zone)
    prev: date = (current.date() - timedelta(days=1))
    start = datetime.combine(prev, time.min, tzinfo=zone)
    end = datetime.combine(prev, time.max, tzinfo=zone)
    return start, end


def join_window(
    planned_start: datetime,
    planned_end: datetime,
    last_end: datetime | None,
) -> tuple[datetime, datetime]:
    """If we already scanned up to last_end, start from that instant so windows join."""
    if last_end is None:
        return planned_start, planned_end
    last = last_end if last_end.tzinfo else last_end.replace(tzinfo=planned_start.tzinfo)
    last = last.astimezone(planned_start.tzinfo)
    if last < planned_start:
        # A gap: start from last_end so nothing is skipped.
        return last, planned_end
    if last >= planned_end:
        # Already scanned this window; still return it so a rerun is possible.
        return planned_start, planned_end
    return last, planned_end


def load_cursor(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_cursor(path: Path, end: datetime, tz_name: str | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "last_end": end.isoformat(),
        "timezone": tz_name or (getattr(end.tzinfo, "key", None) or str(end.tzinfo)),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def cursor_last_end(payload: dict[str, Any]) -> datetime | None:
    raw = payload.get("last_end")
    if not raw:
        return None
    return datetime.fromisoformat(raw)
