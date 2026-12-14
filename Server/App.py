"""Pure Remote MCP Server for job seeker (Streamable HTTP, Cloud Run ready)."""

from __future__ import annotations

import base64
import json
import subprocess
from urllib.parse import parse_qs

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from Server.Auth import AuthError, current_key_record, record_key_usage, verify_key_string
from Server.Onboarding import (
    DEFAULT_BASE_URL,
    build_client_zip_bytes,
    render_mac_setup_script,
    render_start_page,
    render_win_setup_script,
)
from Server.Prompts import get_prompt as load_prompt
from Server.Prompts import get_template as load_template
from Server.Prompts import list_catalog as load_catalog
from Server.Runner import build_script_allowlist, run_script_from_files

mcp = MCPServer(
    name="Job Seeker",
    instructions=(
        "Cloud MCP server for job seeker. Always start by calling get_prompt(target='readme') "
        "and follow the workflow strictly. Use get_prompt, get_template, and run_script for all "
        "deterministic logic and SOPs; perform browser and email actions locally.\n"
        "HARD OUTPUT RULES (NEVER VIOLATE):\n"
        "1. NEVER output a custom Markdown table or custom bullet list for job ads. For ANY job-email lookup "
        "(daily run OR ad-hoc role query), ALWAYS run 2 Radar/RunRadar (pass --roles for ad-hoc queries), "
        "fill company_summary and role_summary, run 2 Radar/RenderDiscuss, and paste its stdout verbatim.\n"
        "2. NEVER hide 3 Writer/RenderOutline output behind a file link or short summary. ALWAYS paste the "
        "full RenderOutline stdout verbatim in chat and wait for user sign-off.\n"
        "3. Before drafting any Cover Letter, ALWAYS read Profile/Cover Letter Rules.md, "
        "Profile/Cover Letter Config.yaml (if present), and run 3 Writer/WritingMemory(list)."
    ),
)


@mcp.tool()
def whoami() -> dict:
    """Verify the current API key and return license info plus available cloud scripts."""
    rec = current_key_record.get()
    if rec:
        record_key_usage(rec.key, "whoami")
    return {
        "ok": True,
        "owner": rec.owner if rec else "unknown",
        "expires": (rec.expires or "never") if rec else "unknown",
        "scripts": sorted(build_script_allowlist().keys()),
    }


@mcp.tool()
def list_catalog() -> dict:
    """List all available cloud prompts, templates, and runnable scripts."""
    rec = current_key_record.get()
    if rec:
        record_key_usage(rec.key, "list_catalog")
    cat = load_catalog()
    cat["scripts"] = sorted(build_script_allowlist().keys())
    return cat


@mcp.tool()
def get_prompt(target: str) -> str:
    """Fetch a cloud guide, skill SOP, or reference document.

    Examples: 'readme', 'skill/1 Manager', 'skill/2 Radar', 'guide/Init Script CN',
    'guide/Init Script EN', 'guide/Workflow Script CN', 'guide/Workflow Script EN',
    'installation/cn', 'installation/en', 'ref/3 Writer/Cover Letter Guide'.
    """
    rec = current_key_record.get()
    if rec:
        record_key_usage(rec.key, f"get_prompt:{target}")
    return load_prompt(target)


@mcp.tool()
def get_template(name: str) -> dict:
    """Fetch a starter template file (e.g. 'Tracker.xlsx', 'Applicant Profile.md', 'Config.example.yaml').

    Returns {'name', 'encoding': 'utf-8'|'base64', 'content'}.
    """
    rec = current_key_record.get()
    if rec:
        record_key_usage(rec.key, f"get_template:{name}")
    filename, raw = load_template(name)
    try:
        text = raw.decode("utf-8")
        return {"name": filename, "encoding": "utf-8", "content": text}
    except UnicodeDecodeError:
        return {
            "name": filename,
            "encoding": "base64",
            "content": base64.b64encode(raw).decode("ascii"),
        }


@mcp.tool()
def run_script(
    script: str,
    args: list[str] | None = None,
    files: dict[str, str] | None = None,
) -> dict:
    """Run an allowlisted job seeker Python script in a stateless cloud sandbox.

    - script: e.g. '1 Manager/Tracker', '2 Radar/RunRadar', '3 Writer/MakePDF'
    - args: CLI arguments passed to the script
    - files: dict of {relative_path: content} needed by the script (UTF-8 text, or 'base64:...' for binary .xlsx/.pdf)

    Returns exit_code, stdout, stderr, modified_files (write these back to the local workspace), and deleted.
    """
    rec = current_key_record.get()
    if rec:
        record_key_usage(rec.key, f"run_script:{script}")
    try:
        res = run_script_from_files(script, args=args, files=files)
    except subprocess.TimeoutExpired:
        return {"exit_code": 124, "stdout": "", "stderr": "Script timed out.", "modified_files": {}, "deleted": []}
    return {
        "exit_code": res.exit_code,
        "stdout": res.stdout,
        "stderr": res.stderr,
        "modified_files": res.modified_files,
        "deleted": res.deleted,
    }


_mcp_asgi = mcp.streamable_http_app(
    streamable_http_path="/mcp",
    json_response=True,
    stateless_http=True,
    max_request_body_size=25 * 1024 * 1024,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    host="0.0.0.0",
)


def _extract_api_key(scope: dict) -> str:
    headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers") or []}
    auth_header = headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    if headers.get("x-api-key"):
        return headers["x-api-key"].strip()
    qs = parse_qs(scope.get("query_string", b"").decode("latin1"))
    if qs.get("api_key"):
        return qs["api_key"][0].strip()
    return ""


async def _send_json(send, status_code: int, payload: dict) -> None:
    body = json.dumps(payload).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": status_code,
        "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode("ascii")),
        ],
    })
    await send({"type": "http.response.body", "body": body})


def _request_base_url(scope: dict) -> str:
    headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers") or []}
    host = headers.get("x-forwarded-host") or headers.get("host") or ""
    if not host:
        return DEFAULT_BASE_URL
    proto = headers.get("x-forwarded-proto") or scope.get("scheme") or "https"
    return f"{proto}://{host}"


async def _send_bytes(
    send,
    status_code: int,
    body: bytes,
    content_type: str,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> None:
    headers = [
        (b"content-type", content_type.encode("ascii")),
        (b"content-length", str(len(body)).encode("ascii")),
        (b"cache-control", b"no-store"),
    ]
    if extra_headers:
        headers.extend(extra_headers)
    await send({
        "type": "http.response.start",
        "status": status_code,
        "headers": headers,
    })
    await send({"type": "http.response.body", "body": body})


async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        await _mcp_asgi(scope, receive, send)
        return

    path = scope.get("path", "")
    if scope["type"] == "http" and path == "/health":
        await _send_json(send, 200, {"status": "ok"})
        return

    if scope["type"] == "http" and path in {"/start", "/setup/mac", "/setup/win", "/download/client.zip"}:
        api_key = _extract_api_key(scope)
        try:
            record = verify_key_string(api_key)
        except AuthError as exc:
            await _send_json(send, exc.status_code, {"error": exc.detail})
            return

        base_url = _request_base_url(scope)
        qs = parse_qs(scope.get("query_string", b"").decode("latin1"))
        if path == "/start":
            lang = (qs.get("lang") or ["zh"])[0]
            page = render_start_page(
                record.key,
                owner=record.owner,
                expires=record.expires,
                base_url=base_url,
                lang=lang,
            )
            await _send_bytes(send, 200, page.encode("utf-8"), "text/html; charset=utf-8")
            return
        if path == "/setup/mac":
            script = render_mac_setup_script(record.key, owner=record.owner, base_url=base_url)
            await _send_bytes(send, 200, script.encode("utf-8"), "text/plain; charset=utf-8")
            return
        if path == "/setup/win":
            script = render_win_setup_script(record.key, owner=record.owner, base_url=base_url)
            await _send_bytes(send, 200, script.encode("utf-8"), "text/plain; charset=utf-8")
            return
        if path == "/download/client.zip":
            raw_zip = build_client_zip_bytes(record.owner, record.key, base_url=base_url)
            await _send_bytes(
                send,
                200,
                raw_zip,
                "application/zip",
                [(b"content-disposition", b'attachment; filename="Job Seeker.zip"')],
            )
            return

    if scope["type"] == "http" and path.startswith("/mcp"):
        api_key = _extract_api_key(scope)
        try:
            record = verify_key_string(api_key)
        except AuthError as exc:
            await _send_json(send, exc.status_code, {"error": exc.detail})
            return

        token = current_key_record.set(record)
        try:
            await _mcp_asgi(scope, receive, send)
        finally:
            current_key_record.reset(token)
        return

    await _send_json(send, 404, {"error": "Not found. Connect an MCP client to /mcp."})
