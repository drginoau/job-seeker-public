"""Local SMTP mailer for Job Seeker Admin Console (deploy onboarding & release update notices)."""

from __future__ import annotations

import html
import json
import os
import re
import smtplib
import ssl
from datetime import date
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Callable

from Server import IssueClient
from Server.Onboarding import STARTUP_PROMPT_EN, STARTUP_PROMPT_ZH

REPO_ROOT = Path(__file__).resolve().parents[1]
MAIL_CONFIG_PATH = REPO_ROOT / "Server" / ".mail_config.json"

_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")

def default_mail_config() -> dict[str, Any]:
    """Built-in defaults. Username and reply-to come from the environment when set.

    JOB_SEEKER_MAIL_USER, JOB_SEEKER_REPLY_TO, JOB_SEEKER_SMTP_HOST, and
    JOB_SEEKER_SMTP_PORT override these. A saved Server/.mail_config.json overrides
    the defaults, and a set environment variable overrides the file.
    """
    return {
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 465,
        "use_ssl": True,
        "username": "",
        "password": "",
        "from_name": "Job Seeker",
        "reply_to": "",
    }


def _apply_mail_env(out: dict[str, Any]) -> None:
    host = os.environ.get("JOB_SEEKER_SMTP_HOST", "").strip()
    if host:
        out["smtp_host"] = host
    port = os.environ.get("JOB_SEEKER_SMTP_PORT", "").strip()
    if port:
        out["smtp_port"] = int(port)
    user = os.environ.get("JOB_SEEKER_MAIL_USER", "").strip()
    if user:
        out["username"] = user
    reply_to = os.environ.get("JOB_SEEKER_REPLY_TO", "").strip()
    if reply_to:
        out["reply_to"] = reply_to
    elif user and not str(out.get("reply_to") or "").strip():
        out["reply_to"] = user


def is_valid_email(value: str) -> bool:
    return bool(_EMAIL_RE.match((value or "").strip()))


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def load_mail_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or MAIL_CONFIG_PATH
    out = default_mail_config()
    if cfg_path.is_file():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                out.update(loaded)
        except Exception:
            pass
    _apply_mail_env(out)
    out["smtp_port"] = int(out.get("smtp_port") or 465)
    out["use_ssl"] = bool(out.get("use_ssl", True))
    return out


def save_mail_config(data: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or MAIL_CONFIG_PATH
    current = load_mail_config(cfg_path)
    updated = dict(current)
    for key in ("smtp_host", "username", "from_name", "reply_to"):
        if key in data:
            updated[key] = str(data.get(key) or "").strip()
    if "smtp_port" in data and str(data.get("smtp_port") or "").strip():
        updated["smtp_port"] = int(data["smtp_port"])
    if "use_ssl" in data:
        updated["use_ssl"] = bool(data["use_ssl"])
    if data.get("clear_password"):
        updated["password"] = ""
    elif "password" in data and str(data.get("password") or "").strip():
        updated["password"] = str(data["password"]).strip().replace(" ", "")
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return updated


def public_mail_config(path: Path | None = None) -> dict[str, Any]:
    cfg = load_mail_config(path)
    pw = str(cfg.get("password") or "")
    return {
        "smtp_host": cfg["smtp_host"],
        "smtp_port": cfg["smtp_port"],
        "use_ssl": cfg["use_ssl"],
        "username": cfg["username"],
        "from_name": cfg["from_name"],
        "reply_to": cfg["reply_to"],
        "has_password": bool(pw),
        "masked_password": ("*" * max(4, len(pw) - 4) + pw[-4:]) if pw else "",
    }


def installation_guide_paths(root: Path | None = None) -> list[Path]:
    base = root or REPO_ROOT
    files = [
        base / "Installation and Update CN.md",
        base / "Installation and Update EN.md",
    ]
    return [p for p in files if p.is_file()]


def send_email(
    to_email: str,
    subject: str,
    body: str,
    attachments: list[Path] | None = None,
    *,
    html_body: str | None = None,
    config: dict[str, Any] | None = None,
) -> None:
    recipient = (to_email or "").strip()
    if not is_valid_email(recipient):
        raise ValueError(f"Invalid recipient email: {to_email!r}")
    cfg = dict(config or load_mail_config())
    username = str(cfg.get("username") or "").strip()
    password = str(cfg.get("password") or "").strip()
    if not username or not password:
        raise RuntimeError("发信邮箱或应用专用密码未配置，请先在后台「发信设置」中填写。")

    from_name = str(cfg.get("from_name") or "Job Seeker").strip()
    reply_to = str(cfg.get("reply_to") or username).strip()
    host = str(cfg.get("smtp_host") or "smtp.gmail.com").strip()
    port = int(cfg.get("smtp_port") or 465)
    use_ssl = bool(cfg.get("use_ssl", True))

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{from_name} <{username}>" if from_name else username
    msg["To"] = recipient
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(body, subtype="plain", charset="utf-8")
    if html_body:
        msg.add_alternative(html_body, subtype="html", charset="utf-8")

    for att in attachments or []:
        p = Path(att)
        if not p.is_file():
            continue
        msg.add_attachment(
            p.read_bytes(),
            maintype="text",
            subtype="markdown",
            filename=p.name,
        )

    ctx = _ssl_context()
    if use_ssl:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=30) as smtp:
            smtp.login(username, password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=30) as smtp:
            smtp.starttls(context=ctx)
            smtp.login(username, password)
            smtp.send_message(msg)


def _wrap_html(inner_html: str) -> str:
    return (
        '<!DOCTYPE html><html><body style="font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',Roboto,sans-serif;'
        'font-size:14px;line-height:1.65;color:#1f2937;margin:0;padding:0;">'
        f"{inner_html}"
        '<p style="margin:0;line-height:1.65;">&nbsp;</p>'
        '<p style="margin:0;line-height:1.65;">&nbsp;</p>'
        "</body></html>"
    )


def _link(url: str, label: str) -> str:
    safe_url = html.escape(url, quote=True)
    safe_label = html.escape(label)
    return f'<a href="{safe_url}" style="color:#0ea5e9;text-decoration:underline;font-weight:600;">{safe_label}</a>'


def _code(text: str) -> str:
    return (
        '<div style="background:#f3f4f6;border:1px solid #e5e7eb;border-radius:6px;'
        'padding:8px 10px;margin:6px 0 10px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px;">'
        f"{html.escape(text)}</div>"
    )


def build_deploy_email(recipient: str, api_key: str, expires: str) -> tuple[str, str, str, list[Path]]:
    s_url = IssueClient.start_url(api_key)
    exp_zh = expires or "永久"
    exp_en = expires or "Never"
    subject = "Job Seeker 已开通 / Your Job Seeker Access Is Ready"
    text_body = (
        f"你好，你的 Job Seeker 已开通（有效期至：{exp_zh}）。\n\n"
        f"1. 打开安装引导页（下载安装包并一键配置各 AI 客户端）：{s_url}\n"
        "2. 接入后在新对话发送：\n"
        f"   {STARTUP_PROMPT_ZH}\n\n"
        "详细安装与更新步骤见附件。\n\n"
        "------------------------------------------------------------\n\n"
        f"Hi, your Job Seeker access is ready (Valid until: {exp_en}).\n\n"
        f"1. Open the Setup Page (download the package & 1-click setup): {s_url}\n"
        "2. Paste in a new chat once connected:\n"
        f"   {STARTUP_PROMPT_EN}\n\n"
        "See the attached guides for setup and update steps.\n\n\n"
    )
    html_body = _wrap_html(
        f"<p>你好，你的 Job Seeker 已开通（有效期至：{html.escape(exp_zh)}）。</p>"
        "<ol style=\"padding-left:20px;margin:8px 0;\">"
        f"<li>打开 {_link(s_url, '安装引导页')}，下载安装包并按提示完成一键配置。</li>"
        f"<li>接入后在新对话发送：{_code(STARTUP_PROMPT_ZH)}</li>"
        "</ol>"
        "<p>详细安装与更新步骤见附件。</p>"
        '<hr style="border:none;border-top:1px solid #e5e7eb;margin:16px 0;">'
        f"<p>Hi, your Job Seeker access is ready (Valid until: {html.escape(exp_en)}).</p>"
        "<ol style=\"padding-left:20px;margin:8px 0;\">"
        f"<li>Open the {_link(s_url, 'Setup Page')} to download the package and finish 1-click setup.</li>"
        f"<li>Paste in a new chat once connected:{_code(STARTUP_PROMPT_EN)}</li>"
        "</ol>"
        "<p>See the attached guides for setup and update steps.</p>"
    )
    return subject, text_body, html_body, installation_guide_paths()


def build_update_email(recipient: str, api_key: str, notes: str = "") -> tuple[str, str, str, list[Path]]:
    s_url = IssueClient.start_url(api_key)
    clean_notes = (notes or "").strip()
    zh_notes_txt = f"更新内容：{clean_notes}\n\n" if clean_notes else ""
    en_notes_txt = f"What's new: {clean_notes}\n\n" if clean_notes else ""
    zh_notes_html = f"<p><b>更新内容：</b>{html.escape(clean_notes)}</p>" if clean_notes else ""
    en_notes_html = f"<p><b>What's new:</b> {html.escape(clean_notes)}</p>" if clean_notes else ""
    subject = "Job Seeker 已更新 / Job Seeker Updated"
    text_body = (
        "你好，Job Seeker 已发布更新。\n\n"
        f"{zh_notes_txt}"
        "请按附件指南在你的 AI 客户端中刷新/重启 job-seeker MCP 并新开对话；"
        f"如需同步本地文件，请打开安装引导页（{s_url}）下载最新版（切勿覆盖 Profile/、Data/、Config/Config.yaml）。\n\n"
        "------------------------------------------------------------\n\n"
        "Hi, a new version of Job Seeker is live.\n\n"
        f"{en_notes_txt}"
        "Please refresh/restart the job-seeker MCP connector in your AI client per the attached guide and start a new chat. "
        f"To sync local entry files if needed, open the Setup Page ({s_url}) to download the latest package "
        "(never overwrite Profile/, Data/, or Config/Config.yaml).\n\n\n"
    )
    html_body = _wrap_html(
        "<p>你好，Job Seeker 已发布更新。</p>"
        f"{zh_notes_html}"
        "<p>请按附件指南在你的 AI 客户端中刷新/重启 <code>job-seeker</code> MCP 并新开对话；"
        f"如需同步本地文件，请打开 {_link(s_url, '安装引导页')} 下载最新版"
        "（切勿覆盖 <code>Profile/</code>、<code>Data/</code>、<code>Config/Config.yaml</code>）。</p>"
        '<hr style="border:none;border-top:1px solid #e5e7eb;margin:16px 0;">'
        "<p>Hi, a new version of Job Seeker is live.</p>"
        f"{en_notes_html}"
        "<p>Please refresh/restart the <code>job-seeker</code> MCP connector in your AI client per the attached guide and start a new chat. "
        f"To sync local entry files if needed, open the {_link(s_url, 'Setup Page')} to download the latest package "
        "(never overwrite <code>Profile/</code>, <code>Data/</code>, or <code>Config/Config.yaml</code>).</p>"
    )
    return subject, text_body, html_body, installation_guide_paths()


def build_test_email() -> tuple[str, str, str, list[Path]]:
    subject = "Job Seeker 发信测试 / SMTP Test Email"
    text_body = (
        "你好，这是一封来自 Job Seeker 后台控制台的测试邮件。\n\n"
        "------------------------------------------------------------\n\n"
        "Hi, this is a test email from Job Seeker Admin Console.\n\n\n"
    )
    html_body = _wrap_html(
        "<p>你好，这是一封来自 Job Seeker 后台控制台的测试邮件。</p>"
        '<hr style="border:none;border-top:1px solid #e5e7eb;margin:16px 0;">'
        "<p>Hi, this is a test email from Job Seeker Admin Console.</p>"
    )
    return subject, text_body, html_body, installation_guide_paths()


def send_deploy_email(
    to_email: str,
    api_key: str,
    expires: str,
    *,
    config: dict[str, Any] | None = None,
) -> None:
    subject, body, html_body, attachments = build_deploy_email(to_email, api_key, expires)
    send_email(to_email, subject, body, attachments, html_body=html_body, config=config)


def is_key_currently_active(meta: dict[str, Any], *, today: date | None = None) -> bool:
    if not bool(meta.get("active", True)):
        return False
    expires = str(meta.get("expires") or "").strip()
    if not expires:
        return True
    try:
        return date.fromisoformat(expires) >= (today or date.today())
    except ValueError:
        return False


def notify_active_customers(
    keys: dict[str, dict[str, Any]],
    notes: str = "",
    *,
    config: dict[str, Any] | None = None,
    log_fn: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    sent: list[str] = []
    skipped: list[str] = []
    failed: list[dict[str, str]] = []
    seen_emails: set[str] = set()

    for api_key, meta in sorted(keys.items(), key=lambda kv: (str(kv[1].get("owner") or "").lower(), kv[0])):
        owner = str(meta.get("owner") or "").strip()
        if not is_key_currently_active(meta):
            skipped.append(f"{owner or api_key} (inactive/expired)")
            continue
        if not is_valid_email(owner):
            skipped.append(f"{owner or api_key} (not an email)")
            continue
        norm_email = owner.lower()
        if norm_email in seen_emails:
            continue
        seen_emails.add(norm_email)
        try:
            subject, body, html_body, attachments = build_update_email(owner, api_key, notes=notes)
            send_email(owner, subject, body, attachments, html_body=html_body, config=config)
            sent.append(owner)
            if log_fn:
                log_fn(f"  ✉ 已发送更新通知 -> {owner}\n")
        except Exception as exc:
            failed.append({"email": owner, "error": str(exc)})
            if log_fn:
                log_fn(f"  ❌ 发送失败 -> {owner}: {exc}\n")

    return {"sent": sent, "skipped": skipped, "failed": failed}
