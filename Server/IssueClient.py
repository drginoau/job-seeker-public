#!/usr/bin/env python3
"""All-in-one admin tool for job seeker Remote MCP: manage users/keys in Firestore & build client zips."""

from __future__ import annotations

import json
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

from Server.Onboarding import (
    DEFAULT_BASE_URL,
    STARTUP_PROMPT_EN,
    STARTUP_PROMPT_ZH,
    build_client_zip_bytes,
    mcp_url as _onboarding_mcp_url,
    start_url as _onboarding_start_url,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CLIENT_DIR = REPO_ROOT / "Client"
DIST_DIR = REPO_ROOT / "Dist"

GCP_PROJECT = "job-seeker-516606"
COLLECTION = "api_keys"
MCP_BASE_URL = f"{DEFAULT_BASE_URL}/mcp"
PLACEHOLDER_MCP_URL = f"{MCP_BASE_URL}?api_key=YOUR_API_KEY"


def _gcloud_bin() -> str:
    found = shutil.which("gcloud")
    if found:
        return found
    for candidate in (
        "/opt/homebrew/bin/gcloud",
        "/usr/local/bin/gcloud",
        "/opt/homebrew/share/google-cloud-sdk/bin/gcloud",
    ):
        if Path(candidate).is_file():
            return candidate
    raise SystemExit("找不到 gcloud 命令，请确认已安装 Google Cloud CLI。")


def _access_token() -> str:
    proc = subprocess.run(
        [_gcloud_bin(), "auth", "print-access-token"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise SystemExit("获取 Google Cloud 登录凭证失败，请先运行 gcloud auth login。")
    return proc.stdout.strip()


def _ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if not ctx.get_ca_certs():
        for candidate in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
            if Path(candidate).is_file():
                return ssl.create_default_context(cafile=candidate)
    return ctx


def _fs_base() -> str:
    return f"https://firestore.googleapis.com/v1/projects/{GCP_PROJECT}/databases/(default)/documents/{COLLECTION}"


def _fs_request(method: str, url: str, body: dict | None = None) -> dict:
    token = _access_token()
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "x-goog-user-project": GCP_PROJECT,
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"Firestore 请求失败 ({exc.code}): {err}") from exc


def _to_fs_fields(meta: dict) -> dict:
    return {
        "fields": {
            "owner": {"stringValue": str(meta.get("owner") or "")},
            "expires": {"stringValue": str(meta.get("expires") or "")},
            "active": {"booleanValue": bool(meta.get("active", True))},
            "notes": {"stringValue": str(meta.get("notes") or "")},
        }
    }


def _from_fs_doc(doc: dict) -> tuple[str, dict]:
    name = doc.get("name", "")
    key = name.rsplit("/", 1)[-1]
    fields = doc.get("fields") or {}
    raw_count = fields.get("call_count", {}).get("integerValue", 0)
    try:
        call_count = int(raw_count)
    except (TypeError, ValueError):
        call_count = 0
    return key, {
        "owner": fields.get("owner", {}).get("stringValue", ""),
        "expires": fields.get("expires", {}).get("stringValue", ""),
        "active": fields.get("active", {}).get("booleanValue", True),
        "notes": fields.get("notes", {}).get("stringValue", ""),
        "last_seen": fields.get("last_seen", {}).get("stringValue", ""),
        "call_count": call_count,
        "last_tool": fields.get("last_tool", {}).get("stringValue", ""),
    }


def list_keys() -> dict[str, dict]:
    res = _fs_request("GET", f"{_fs_base()}?pageSize=200")
    out: dict[str, dict] = {}
    for doc in res.get("documents") or []:
        k, meta = _from_fs_doc(doc)
        out[k] = meta
    return out


def save_key(api_key: str, meta: dict) -> None:
    mask_params = "&".join(
        f"updateMask.fieldPaths={field}" for field in ("owner", "expires", "active", "notes")
    )
    doc_url = f"{_fs_base()}/{urllib.parse.quote(api_key, safe='')}?{mask_params}"
    _fs_request("PATCH", doc_url, _to_fs_fields(meta))


def delete_key(api_key: str) -> None:
    doc_url = f"{_fs_base()}/{urllib.parse.quote(api_key, safe='')}"
    _fs_request("DELETE", doc_url)


def _generate_complex_key() -> str:
    return f"js_live_{secrets.token_urlsafe(32)}"


def _safe_filename(text: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", text.strip())
    return cleaned.strip("_") or "customer"


def mcp_url(api_key: str) -> str:
    return _onboarding_mcp_url(api_key, DEFAULT_BASE_URL)


def start_url(api_key: str) -> str:
    return _onboarding_start_url(api_key, DEFAULT_BASE_URL)


def download_url(api_key: str) -> str:
    key = urllib.parse.quote(api_key.strip(), safe="._-")
    return f"{DEFAULT_BASE_URL}/download/client.zip?api_key={key}"


def _mcp_url(api_key: str) -> str:
    return mcp_url(api_key)


def build_delivery_message(owner: str, api_key: str, expires: str, lang: str = "zh") -> str:
    url = mcp_url(api_key)
    s_url = start_url(api_key)
    d_url = download_url(api_key)
    exp_zh = expires or "永久"
    exp_en = expires or "Never"
    if lang.lower().startswith("en"):
        return (
            f"Hi {owner}, your Job Seeker account is ready (Valid until: {exp_en}).\n\n"
            f"1-Click Setup Page (pick your AI app & follow 2 steps):\n{s_url}\n\n"
            f"Direct Zip Download (always latest):\n{d_url}\n\n"
            f"Personal MCP URL (for ChatGPT / Claude / Muse Connectors):\n{url}\n\n"
            "Startup Prompt (paste in a new chat):\n"
            f"{STARTUP_PROMPT_EN}"
        )
    return (
        f"{owner} 你好，你的 Job Seeker 已开通（有效期至：{exp_zh}）。\n\n"
        f"专属一键安装引导页（点开选你的 AI 工具，2 步搞定）：\n{s_url}\n\n"
        f"专属最新压缩包直链：\n{d_url}\n\n"
        f"专属 MCP 链接（ChatGPT / Claude / Muse 连接器用）：\n{url}\n\n"
        "首句启动语（新开对话直接粘贴发送）：\n"
        f"{STARTUP_PROMPT_ZH}"
    )


def build_client_zip(owner: str, api_key: str) -> Path:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    stamp = date.today().strftime("%Y%m%d")
    zip_name = f"Job Seeker-{_safe_filename(owner)}-{stamp}.zip"
    zip_path = DIST_DIR / zip_name
    zip_path.write_bytes(build_client_zip_bytes(owner, api_key, DEFAULT_BASE_URL))
    return zip_path


def _build_client_zip(owner: str, api_key: str) -> Path:
    return build_client_zip(owner, api_key)


def issue_client(owner: str, days: int, notes: str = "", *, build_zip: bool = False) -> dict:
    clean_owner = owner.strip() or f"client-{date.today().strftime('%Y%m%d')}-{secrets.token_hex(2)}"
    expires = "" if days <= 0 else (date.today() + timedelta(days=days)).isoformat()
    api_key = _generate_complex_key()
    meta = {"owner": clean_owner, "expires": expires, "active": True, "notes": notes.strip()}
    save_key(api_key, meta)
    zip_path = build_client_zip(clean_owner, api_key) if build_zip else None
    return {
        "api_key": api_key,
        "owner": clean_owner,
        "expires": expires,
        "active": True,
        "notes": meta["notes"],
        "mcp_url": mcp_url(api_key),
        "start_url": start_url(api_key),
        "download_url": download_url(api_key),
        "zip_path": str(zip_path) if zip_path else "",
        "delivery_zh": build_delivery_message(clean_owner, api_key, expires, "zh"),
        "delivery_en": build_delivery_message(clean_owner, api_key, expires, "en"),
    }


def renew_client(api_key: str, meta: dict, days: int) -> dict:
    updated = dict(meta)
    updated["expires"] = "" if days <= 0 else (date.today() + timedelta(days=days)).isoformat()
    updated["active"] = True
    save_key(api_key, updated)
    return updated


def set_client_active(api_key: str, meta: dict, active: bool) -> dict:
    updated = dict(meta)
    updated["active"] = bool(active)
    save_key(api_key, updated)
    return updated


def update_client_notes(api_key: str, meta: dict, notes: str) -> dict:
    updated = dict(meta)
    updated["notes"] = notes.strip()
    save_key(api_key, updated)
    return updated


def update_client_owner(api_key: str, meta: dict, owner: str) -> dict:
    updated = dict(meta)
    updated["owner"] = owner.strip()
    save_key(api_key, updated)
    return updated
