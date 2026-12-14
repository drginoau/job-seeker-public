"""API key authentication backed by Firestore (with local env fallback)."""

from __future__ import annotations

import contextvars
import json
import os
import threading
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_KEYS_FILE = REPO_ROOT / "Server" / "keys.json"
COLLECTION_NAME = "api_keys"

_firestore_client = None
current_key_record: contextvars.ContextVar[KeyRecord | None] = contextvars.ContextVar(
    "current_key_record", default=None
)


class AuthError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class KeyRecord:
    key: str
    owner: str = "customer"
    expires: str = ""  # YYYY-MM-DD, empty = never expires
    active: bool = True
    notes: str = ""
    last_seen: str = ""
    call_count: int = 0
    last_tool: str = ""


def _use_firestore() -> bool:
    return os.environ.get("JOB_SEEKER_USE_FIRESTORE", "").strip().lower() in ("1", "true", "yes")


def _get_firestore():
    global _firestore_client
    if _firestore_client is None:
        from google.cloud import firestore  # type: ignore

        _firestore_client = firestore.Client()
    return _firestore_client


def _check_active_and_expiry(active: bool, expires: str) -> None:
    if not active:
        raise AuthError(403, "API key is disabled.")
    if expires:
        try:
            exp_date = date.fromisoformat(expires)
        except ValueError:
            exp_date = None
        if exp_date is not None and date.today() > exp_date:
            raise AuthError(403, f"API key expired on {expires}.")


def _verify_firestore(api_key: str) -> KeyRecord:
    db = _get_firestore()
    snap = db.collection(COLLECTION_NAME).document(api_key).get()
    if not snap.exists:
        raise AuthError(401, "Invalid API key.")
    data = snap.to_dict() or {}
    active = bool(data.get("active", True))
    expires = str(data.get("expires") or "")
    owner = str(data.get("owner") or "customer")
    notes = str(data.get("notes") or "")
    last_seen = str(data.get("last_seen") or "")
    call_count = int(data.get("call_count") or 0)
    last_tool = str(data.get("last_tool") or "")
    _check_active_and_expiry(active, expires)
    return KeyRecord(
        key=api_key,
        owner=owner,
        expires=expires,
        active=active,
        notes=notes,
        last_seen=last_seen,
        call_count=call_count,
        last_tool=last_tool,
    )


def record_key_usage(api_key: str | None, tool_name: str = "") -> None:
    """Best-effort async usage telemetry in Firestore; never raises or blocks."""
    key = (api_key or "").strip()
    if not key or not _use_firestore():
        return

    def _worker() -> None:
        try:
            from google.cloud import firestore  # type: ignore

            db = _get_firestore()
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            payload: dict = {
                "last_seen": now_iso,
                "call_count": firestore.Increment(1),
            }
            if tool_name:
                payload["last_tool"] = tool_name
            db.collection(COLLECTION_NAME).document(key).set(payload, merge=True)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


def _load_local_keys() -> dict[str, KeyRecord]:
    records: dict[str, KeyRecord] = {}
    raw_env = os.environ.get("JOB_SEEKER_API_KEYS", "").strip()
    if raw_env:
        if raw_env.startswith("{"):
            data = json.loads(raw_env)
            for key, meta in data.items():
                if isinstance(meta, dict):
                    records[key] = KeyRecord(
                        key=key,
                        owner=str(meta.get("owner", "customer")),
                        expires=str(meta.get("expires", "")),
                        active=bool(meta.get("active", True)),
                    )
                else:
                    records[key] = KeyRecord(key=key, owner=str(meta))
        else:
            for item in raw_env.split(","):
                item = item.strip()
                if item:
                    records[item] = KeyRecord(key=item)

    keys_file = Path(os.environ.get("JOB_SEEKER_KEYS_FILE", str(DEFAULT_KEYS_FILE)))
    if keys_file.is_file():
        data = json.loads(keys_file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            for key, meta in data.items():
                if isinstance(meta, dict):
                    records[key] = KeyRecord(
                        key=key,
                        owner=str(meta.get("owner", "customer")),
                        expires=str(meta.get("expires", "")),
                        active=bool(meta.get("active", True)),
                    )
                else:
                    records[key] = KeyRecord(key=key, owner=str(meta))
    return records


def verify_key_string(api_key: str | None) -> KeyRecord:
    if not api_key or not api_key.strip():
        raise AuthError(401, "Missing API key. Pass ?api_key=... or Authorization: Bearer <key>.")
    key = api_key.strip()
    if _use_firestore():
        return _verify_firestore(key)
    record = _load_local_keys().get(key)
    if record is None:
        raise AuthError(401, "Invalid API key.")
    _check_active_and_expiry(record.active, record.expires)
    return record
