#!/usr/bin/env python3
"""Localhost Web Admin Console for Job Seeker (customers, packages, tests, Cloud Run deploy, Git sync)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from datetime import date, datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from Server import IssueClient, Mailer  # noqa: E402

_OPS_LOCK = threading.Lock()
_OPS_STATE: dict[str, Any] = {
    "running": False,
    "task": "",
    "exit_code": None,
    "logs": "",
}


def _append_log(line: str) -> None:
    with _OPS_LOCK:
        _OPS_STATE["logs"] += line


def _compute_key_row(api_key: str, meta: dict[str, Any]) -> dict[str, Any]:
    expires = str(meta.get("expires") or "")
    active = bool(meta.get("active", True))
    days_left: int | None = None
    if expires:
        try:
            days_left = (date.fromisoformat(expires) - date.today()).days
        except ValueError:
            days_left = None

    if not active:
        status_tag = "disabled"
    elif days_left is not None and days_left < 0:
        status_tag = "expired"
    elif days_left is not None and days_left <= 7:
        status_tag = "expiring"
    else:
        status_tag = "active"

    owner = str(meta.get("owner") or "")
    return {
        "api_key": api_key,
        "masked_key": f"{api_key[:14]}...{api_key[-6:]}" if len(api_key) > 24 else api_key,
        "owner": owner,
        "expires": expires,
        "days_left": days_left,
        "active": active,
        "status_tag": status_tag,
        "notes": str(meta.get("notes") or ""),
        "last_seen": str(meta.get("last_seen") or ""),
        "call_count": int(meta.get("call_count") or 0),
        "last_tool": str(meta.get("last_tool") or ""),
        "mcp_url": IssueClient.mcp_url(api_key),
        "start_url": IssueClient.start_url(api_key),
        "download_url": IssueClient.download_url(api_key),
        "is_email": Mailer.is_valid_email(owner),
        "delivery_zh": IssueClient.build_delivery_message(owner, api_key, expires, "zh"),
        "delivery_en": IssueClient.build_delivery_message(owner, api_key, expires, "en"),
    }


def _open_path_in_os(target: Path, *, reveal: bool = False) -> None:
    if sys.platform == "darwin":
        cmd = ["open", "-R", str(target)] if reveal else ["open", str(target)]
    elif sys.platform == "win32":
        cmd = ["explorer", "/select,", str(target)] if reveal else ["explorer", str(target)]
    else:
        cmd = ["xdg-open", str(target.parent if reveal else target)]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _run_subprocess_streaming(cmd: list[str], cwd: Path) -> int:
    _append_log(f"$ {' '.join(cmd)}\n")
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        _append_log(line)
    return proc.wait()


def _gcloud_cmd() -> str:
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
    return "gcloud"


def _run_ops_task(
    task: str,
    *,
    notify_after_deploy: bool = False,
    update_notes: str = "",
) -> None:
    exit_code = 0
    try:
        if task == "test":
            exit_code = _run_subprocess_streaming(
                [sys.executable, "-m", "unittest", "discover", "-s", "Tests", "-p", "Test*.py"],
                REPO_ROOT,
            )
        elif task == "deploy":
            _append_log("==> [1/2] 运行全套单元测试门禁...\n")
            exit_code = _run_subprocess_streaming(
                [sys.executable, "-m", "unittest", "discover", "-s", "Tests", "-p", "Test*.py"],
                REPO_ROOT,
            )
            if exit_code != 0:
                _append_log("\n❌ 测试未通过，已中止 Cloud Run 部署。\n")
            else:
                _append_log("\n==> [2/2] 测试通过，开始部署到 Google Cloud Run...\n")
                exit_code = _run_subprocess_streaming(
                    [
                        _gcloud_cmd(),
                        "run",
                        "deploy",
                        "job-seeker-api",
                        "--source",
                        ".",
                        "--region",
                        "australia-southeast1",
                        "--project",
                        IssueClient.GCP_PROJECT,
                        "--allow-unauthenticated",
                        "--memory",
                        "1Gi",
                        "--timeout",
                        "120",
                        "--quiet",
                        "--set-env-vars",
                        "JOB_SEEKER_USE_FIRESTORE=1",
                    ],
                    REPO_ROOT,
                )
                if exit_code == 0:
                    _append_log("\n✅ Cloud Run 部署成功！所有现有客户已同步为最新版本。\n")
                    if notify_after_deploy:
                        _append_log("\n==> [3/3] 正在向所有生效客户邮箱发送更新通知...\n")
                        res = Mailer.notify_active_customers(
                            IssueClient.list_keys(),
                            notes=update_notes,
                            log_fn=_append_log,
                        )
                        _append_log(
                            f"\n通知汇总：成功 {len(res['sent'])}，跳过 {len(res['skipped'])}，失败 {len(res['failed'])}\n"
                        )
                        if res["failed"]:
                            exit_code = 1
        elif task == "notify_update":
            _append_log("==> 正在向所有生效客户邮箱发送更新通知...\n")
            res = Mailer.notify_active_customers(
                IssueClient.list_keys(),
                notes=update_notes,
                log_fn=_append_log,
            )
            _append_log(
                f"\n通知汇总：成功 {len(res['sent'])}，跳过 {len(res['skipped'])}，失败 {len(res['failed'])}\n"
            )
            if res["skipped"]:
                _append_log("跳过记录：" + ", ".join(res["skipped"]) + "\n")
            exit_code = 1 if res["failed"] else 0
        elif task == "git_sync":
            if not (REPO_ROOT / ".git").exists():
                _append_log(
                    "当前目录尚未初始化 Git 仓库（未找到 .git）。\n"
                    "请先在项目根目录执行一次：\n"
                    "  git init\n"
                    "  git remote add origin <你的 GitHub 仓库地址>\n"
                    "然后再点击「同步 GitHub」。\n"
                )
                exit_code = 1
            else:
                exit_code = _run_subprocess_streaming(["git", "status", "-sb"], REPO_ROOT)
                if exit_code == 0:
                    _run_subprocess_streaming(["git", "add", "-A"], REPO_ROOT)
                    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                    commit_code = _run_subprocess_streaming(
                        ["git", "commit", "-m", f"Update Job Seeker ({stamp})"],
                        REPO_ROOT,
                    )
                    if commit_code != 0:
                        _append_log("（没有新的暂存变更需要提交，尝试直接推送...）\n")
                    exit_code = _run_subprocess_streaming(["git", "push"], REPO_ROOT)
        elif task == "open_dist":
            IssueClient.DIST_DIR.mkdir(parents=True, exist_ok=True)
            _open_path_in_os(IssueClient.DIST_DIR, reveal=False)
            _append_log(f"已打开目录：{IssueClient.DIST_DIR}\n")
            exit_code = 0
        else:
            _append_log(f"未知任务：{task}\n")
            exit_code = 1
    except Exception as exc:
        _append_log(f"\n执行出错：{exc}\n")
        exit_code = 1
    finally:
        with _OPS_LOCK:
            _OPS_STATE["running"] = False
            _OPS_STATE["exit_code"] = exit_code


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Job Seeker 后台控制台</title>
<style>
  :root {
    --bg: #0f172a;
    --panel: #1e293b;
    --panel-2: #0b1220;
    --border: #334155;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --accent-2: #0ea5e9;
    --ok: #22c55e;
    --warn: #f59e0b;
    --err: #ef4444;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }
  .wrap { max-width: 1220px; margin: 0 auto; padding: 24px 20px 60px; }
  header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 14px; margin-bottom: 20px; }
  h1 { margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.01em; }
  .sub { color: var(--muted); font-size: 13px; }
  .ops { display: flex; flex-wrap: wrap; gap: 8px; }
  button {
    border: 1px solid var(--border); background: var(--panel); color: var(--text);
    padding: 8px 13px; border-radius: 8px; cursor: pointer; font-size: 13px; font-weight: 500;
    transition: background .15s, border-color .15s;
  }
  button:hover { background: #293548; border-color: #475569; }
  button.primary { background: var(--accent-2); border-color: var(--accent-2); color: #fff; }
  button.primary:hover { background: var(--accent); border-color: var(--accent); color: #0b1220; }
  button.danger { color: #fca5a5; border-color: #7f1d1d; }
  button.danger:hover { background: #7f1d1d; color: #fff; }
  button.sm { padding: 4px 9px; font-size: 12px; border-radius: 6px; }
  button:disabled { opacity: 0.5; cursor: not-allowed; }
  .kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px; }
  .kpi { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }
  .kpi .label { color: var(--muted); font-size: 12px; }
  .kpi .val { font-size: 26px; font-weight: 700; margin-top: 4px; }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 16px; margin-bottom: 18px; }
  .card h2 { margin: 0 0 12px; font-size: 15px; font-weight: 600; }
  .form-row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
  input, select {
    background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
    padding: 8px 11px; border-radius: 8px; font-size: 13px; outline: none;
  }
  input:focus { border-color: var(--accent); }
  .pills { display: flex; flex-wrap: wrap; gap: 6px; }
  .pill { padding: 6px 11px; border-radius: 999px; font-size: 12px; background: var(--panel-2); border: 1px solid var(--border); cursor: pointer; }
  .pill.active { background: var(--accent-2); border-color: var(--accent-2); color: #fff; }
  .toolbar { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10px; margin-bottom: 12px; align-items: center; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); vertical-align: middle; }
  th { color: var(--muted); font-weight: 600; font-size: 12px; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; }
  .b-active { background: rgba(34,197,94,.16); color: #86efac; }
  .b-expiring { background: rgba(245,158,11,.18); color: #fcd34d; }
  .b-expired, .b-disabled { background: rgba(239,68,68,.18); color: #fca5a5; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }
  .muted { color: var(--muted); font-size: 12px; }
  .actions { display: flex; flex-wrap: wrap; gap: 4px; }
  pre.log {
    background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px;
    padding: 12px; max-height: 240px; overflow: auto; font-size: 12px; white-space: pre-wrap; margin: 10px 0 0;
  }
  .modal-bg {
    position: fixed; inset: 0; background: rgba(2,6,23,.75); display: none;
    align-items: center; justify-content: center; padding: 20px; z-index: 50;
  }
  .modal { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; max-width: 680px; width: 100%; padding: 18px; }
  .modal textarea { width: 100%; min-height: 170px; background: var(--panel-2); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 10px; font-size: 12px; font-family: inherit; }
  .toast { position: fixed; right: 20px; bottom: 20px; background: #0ea5e9; color: #0b1220; font-weight: 600; padding: 9px 14px; border-radius: 8px; display: none; z-index: 60; }
  @media (max-width: 820px) { .kpis { grid-template-columns: repeat(2, 1fr); } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Job Seeker 后台控制台</h1>
      <div class="sub">纯本地管理 · 客户发卡 / 活跃追踪 / 一键测试部署 / GitHub 同步</div>
    </div>
    <div class="ops">
      <button onclick="openMailModal()">发信设置</button>
      <button onclick="runOp('test')">运行测试</button>
      <button class="primary" onclick="runDeploy()">测试并部署 Cloud Run</button>
      <button onclick="runNotifyUpdate()">群发更新通知</button>
      <button onclick="runOp('git_sync')">同步 GitHub</button>
      <button onclick="runOp('open_dist')">打开 Dist 目录</button>
      <button onclick="loadKeys()">刷新列表</button>
    </div>
  </header>

  <div class="card" style="padding:12px 16px;">
    <div class="form-row">
      <label style="display:flex;align-items:center;gap:6px;font-size:13px;cursor:pointer;">
        <input type="checkbox" id="notify-after-deploy">
        <span>部署成功后自动给生效客户发更新邮件（附中英文 Installation &amp; Update 指南）</span>
      </label>
      <input id="update-notes" placeholder="更新说明（可选，会写入更新提醒邮件正文）" style="min-width:260px;flex:1;">
    </div>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="label">总客户数</div><div class="val" id="k-total">-</div></div>
    <div class="kpi"><div class="label">启用中</div><div class="val" id="k-active">-</div></div>
    <div class="kpi"><div class="label">7 天内到期 / 已过期</div><div class="val" id="k-expiring">-</div></div>
    <div class="kpi"><div class="label">近 7 天活跃</div><div class="val" id="k-recent">-</div></div>
  </div>

  <div class="card" id="ops-card" style="display:none;">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <h2 id="ops-title" style="margin:0;">任务输出</h2>
      <button class="sm" onclick="document.getElementById('ops-card').style.display='none'">隐藏</button>
    </div>
    <pre class="log" id="ops-log"></pre>
  </div>

  <div class="card">
    <h2>新建客户激活码（客户邮箱为主标识）</h2>
    <div class="form-row">
      <input id="new-owner" type="email" placeholder="客户邮箱（如 alice@example.com）" style="min-width:240px;flex:1;">
      <div class="pills" id="day-pills">
        <span class="pill" data-days="30" onclick="pickDays(30, this)">30 天</span>
        <span class="pill active" data-days="90" onclick="pickDays(90, this)">90 天</span>
        <span class="pill" data-days="365" onclick="pickDays(365, this)">365 天</span>
        <span class="pill" data-days="0" onclick="pickDays(0, this)">永久</span>
      </div>
      <input id="new-days" type="number" min="0" value="90" style="width:90px;" title="有效天数">
      <input id="new-notes" placeholder="客户姓名 / 备注（可选）" style="min-width:160px;flex:1;">
      <label style="display:flex;align-items:center;gap:6px;font-size:13px;cursor:pointer;">
        <input type="checkbox" id="new-send-email" checked>
        <span>同时发部署邮件</span>
      </label>
      <button class="primary" id="btn-issue" onclick="issueCustomer()">发卡</button>
    </div>
  </div>

  <div class="card">
    <div class="toolbar">
      <div class="pills" id="filter-pills">
        <span class="pill active" onclick="setFilter('all', this)">全部</span>
        <span class="pill" onclick="setFilter('active', this)">启用中</span>
        <span class="pill" onclick="setFilter('expiring', this)">快到期</span>
        <span class="pill" onclick="setFilter('expired', this)">已过期</span>
        <span class="pill" onclick="setFilter('disabled', this)">已停用</span>
      </div>
      <input id="search-box" placeholder="搜索客户名 / Key / 备注..." oninput="renderTable()" style="min-width:240px;">
    </div>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr>
            <th>客户邮箱</th>
            <th>状态</th>
            <th>到期日</th>
            <th>活跃度</th>
            <th>姓名 / 备注</th>
            <th>快捷操作</th>
          </tr>
        </thead>
        <tbody id="keys-body"><tr><td colspan="6" class="muted">加载中...</td></tr></tbody>
      </table>
    </div>
  </div>
</div>

<div class="modal-bg" id="delivery-modal" onclick="if(event.target===this)closeModal()">
  <div class="modal">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <h2 id="modal-title" style="margin:0;">客户交付文案</h2>
      <button class="sm" onclick="closeModal()">关闭</button>
    </div>
    <div class="muted" id="modal-start-url" style="margin-bottom:4px;word-break:break-all;"></div>
    <div class="muted" id="modal-url" style="margin-bottom:8px;word-break:break-all;"></div>
    <div class="pills" style="margin-bottom:8px;">
      <span class="pill active" id="tab-zh" onclick="switchLang('zh')">中文文案</span>
      <span class="pill" id="tab-en" onclick="switchLang('en')">English</span>
    </div>
    <textarea id="modal-text" readonly></textarea>
    <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px;justify-content:flex-end;">
      <button onclick="window.open(currentModalStartUrl, '_blank')">预览引导页</button>
      <button onclick="copyText(currentModalStartUrl, '已复制引导页链接')">复制引导页链接</button>
      <button onclick="copyText(currentModalUrl, '已复制 MCP 链接')">复制 MCP 链接</button>
      <button class="primary" onclick="copyText(document.getElementById('modal-text').value, '已复制交付文案')">一键复制交付文案</button>
    </div>
  </div>
</div>

<div class="modal-bg" id="mail-modal" onclick="if(event.target===this)closeMailModal()">
  <div class="modal" style="max-width:560px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <h2 style="margin:0;">SMTP 发信设置（默认 Gmail）</h2>
      <button class="sm" onclick="closeMailModal()">关闭</button>
    </div>
    <div class="muted" style="margin-bottom:10px;">
      Gmail 需先在 Google 账号开启两步验证，再搜索「应用专用密码 / App passwords」生成 16 位密码粘贴到下方（密码仅存本机 <code>Server/.mail_config.json</code>，不上传云端）。
    </div>
    <div style="display:grid;grid-template-columns:1fr 110px;gap:8px;margin-bottom:8px;">
      <input id="mail-host" placeholder="SMTP Host (smtp.gmail.com)">
      <input id="mail-port" type="number" placeholder="465">
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px;">
      <input id="mail-user" placeholder="发件邮箱 (you@example.com)">
      <input id="mail-pass" type="password" placeholder="16 位应用专用密码（留空不改）">
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
      <input id="mail-from-name" placeholder="发件显示名 (Job Seeker)">
      <input id="mail-reply-to" placeholder="Reply-To 回复邮箱">
    </div>
    <div class="muted" id="mail-status" style="margin-bottom:10px;"></div>
    <div style="display:flex;flex-wrap:wrap;gap:8px;justify-content:flex-end;">
      <button onclick="sendTestMail()">发送测试邮件</button>
      <button class="primary" onclick="saveMailConfig()">保存设置</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
let ALL_KEYS = [];
let CURRENT_FILTER = 'all';
let CURRENT_MODAL_ROW = null;
let CURRENT_MODAL_LANG = 'zh';
let currentModalUrl = '';
let currentModalStartUrl = '';
let OPS_TIMER = null;

function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.display = 'block';
  setTimeout(() => { el.style.display = 'none'; }, 2200);
}

function copyText(text, msg) {
  navigator.clipboard.writeText(text).then(() => toast(msg || '已复制'));
}

function pickDays(d, el) {
  document.getElementById('new-days').value = d;
  document.querySelectorAll('#day-pills .pill').forEach(p => p.classList.remove('active'));
  el.classList.add('active');
}

function setFilter(f, el) {
  CURRENT_FILTER = f;
  document.querySelectorAll('#filter-pills .pill').forEach(p => p.classList.remove('active'));
  el.classList.add('active');
  renderTable();
}

async function api(path, method='GET', body=null) {
  const opts = { method, headers: {} };
  if (body !== null) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
  return data;
}

async function loadKeys() {
  try {
    const data = await api('/api/keys');
    ALL_KEYS = data.keys || [];
    updateKpis();
    renderTable();
  } catch (err) {
    document.getElementById('keys-body').innerHTML = `<tr><td colspan="6" style="color:#fca5a5;">读取失败：${escapeHtml(err.message)}</td></tr>`;
  }
}

function updateKpis() {
  const now = Date.now();
  const weekMs = 7 * 86400 * 1000;
  document.getElementById('k-total').textContent = ALL_KEYS.length;
  document.getElementById('k-active').textContent = ALL_KEYS.filter(k => k.status_tag === 'active' || k.status_tag === 'expiring').length;
  document.getElementById('k-expiring').textContent = ALL_KEYS.filter(k => k.status_tag === 'expiring' || k.status_tag === 'expired').length;
  document.getElementById('k-recent').textContent = ALL_KEYS.filter(k => k.last_seen && (now - Date.parse(k.last_seen)) <= weekMs).length;
}

function escapeHtml(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function renderTable() {
  const q = document.getElementById('search-box').value.trim().toLowerCase();
  const rows = ALL_KEYS.filter(r => {
    if (CURRENT_FILTER !== 'all' && r.status_tag !== CURRENT_FILTER) return false;
    if (!q) return true;
    return (r.owner + ' ' + r.api_key + ' ' + r.notes).toLowerCase().includes(q);
  });
  const tbody = document.getElementById('keys-body');
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="muted">没有匹配的客户记录。</td></tr>';
    return;
  }
  const badgeText = { active: '启用中', expiring: '快到期', expired: '已过期', disabled: '已停用' };
  tbody.innerHTML = rows.map(r => {
    const exp = r.expires ? `${r.expires}${r.days_left !== null ? ` (${r.days_left}天)` : ''}` : '永久';
    const seen = r.last_seen ? r.last_seen.replace('T', ' ').replace('Z', '') : '尚未使用';
    const usage = `${r.call_count} 次 · ${seen}${r.last_tool ? `<div class="muted">${escapeHtml(r.last_tool)}</div>` : ''}`;
    const toggleBtn = r.active
      ? `<button class="sm" onclick="keyAction('${r.api_key}','toggle',{active:false})">停用</button>`
      : `<button class="sm" onclick="keyAction('${r.api_key}','toggle',{active:true})">启用</button>`;
    const emailWarn = r.is_email ? '' : `<span class="badge b-expiring" style="margin-left:6px;">非邮箱</span>`;
    return `<tr>
      <td><div><b>${escapeHtml(r.owner)}</b>${emailWarn} <button class="sm" onclick="editOwner('${r.api_key}')">改邮箱</button></div><div class="mono muted">${escapeHtml(r.masked_key)}</div></td>
      <td><span class="badge b-${r.status_tag}">${badgeText[r.status_tag] || r.status_tag}</span></td>
      <td>${escapeHtml(exp)}</td>
      <td>${usage}</td>
      <td><span class="muted">${escapeHtml(r.notes) || '-'}</span> <button class="sm" onclick="editNotes('${r.api_key}')">改</button></td>
      <td>
        <div class="actions">
          <button class="sm" onclick="keyAction('${r.api_key}','renew',{days:30})">+30天</button>
          <button class="sm" onclick="keyAction('${r.api_key}','renew',{days:90})">+90天</button>
          <button class="sm" onclick="keyAction('${r.api_key}','renew',{days:0})">永久</button>
          ${toggleBtn}
          <button class="sm primary" onclick="keyAction('${r.api_key}','send_deploy_email',{})">发部署邮件</button>
          <button class="sm" onclick="openDelivery('${r.api_key}')">交付文案</button>
          <button class="sm" onclick="keyAction('${r.api_key}','repack',{})">生成压缩包</button>
          <button class="sm danger" onclick="deleteKey('${r.api_key}','${escapeHtml(r.owner)}')">删除</button>
        </div>
      </td>
    </tr>`;
  }).join('');
}

async function issueCustomer() {
  const btn = document.getElementById('btn-issue');
  btn.disabled = true;
  try {
    const owner = document.getElementById('new-owner').value.trim();
    const days = parseInt(document.getElementById('new-days').value || '90', 10);
    const notes = document.getElementById('new-notes').value;
    const send_email = document.getElementById('new-send-email').checked;
    const res = await api('/api/keys', 'POST', { owner, days, notes, send_email });
    if (res.email_sent) {
      toast('发卡成功，已发送部署邮件');
    } else if (res.email_error) {
      alert('发卡成功，但邮件发送失败：' + res.email_error);
    } else {
      toast('发卡成功');
    }
    document.getElementById('new-owner').value = '';
    document.getElementById('new-notes').value = '';
    await loadKeys();
    openDeliveryByData(res.client);
  } catch (err) {
    alert('发卡失败：' + err.message);
  } finally {
    btn.disabled = false;
  }
}

async function editOwner(apiKey) {
  const row = ALL_KEYS.find(k => k.api_key === apiKey);
  const next = prompt('请输入客户邮箱：', row ? row.owner : '');
  if (next === null || !next.trim()) return;
  await keyAction(apiKey, 'owner', { owner: next.trim() });
}

async function keyAction(apiKey, action, extra) {
  try {
    const res = await api('/api/keys/action', 'POST', { api_key: apiKey, action, ...extra });
    toast(res.message || '操作成功');
    await loadKeys();
  } catch (err) {
    alert('操作失败：' + err.message);
  }
}

async function editNotes(apiKey) {
  const row = ALL_KEYS.find(k => k.api_key === apiKey);
  const next = prompt('请输入备注：', row ? row.notes : '');
  if (next === null) return;
  await keyAction(apiKey, 'notes', { notes: next });
}

async function deleteKey(apiKey, owner) {
  if (!confirm(`确认永久删除客户「${owner}」的激活码？`)) return;
  await keyAction(apiKey, 'delete', {});
}

function openDelivery(apiKey) {
  const row = ALL_KEYS.find(k => k.api_key === apiKey);
  if (row) openDeliveryByData(row);
}

function openDeliveryByData(row) {
  CURRENT_MODAL_ROW = row;
  currentModalUrl = row.mcp_url;
  currentModalStartUrl = row.start_url || row.mcp_url;
  document.getElementById('modal-title').textContent = `客户交付文案 · ${row.owner}`;
  document.getElementById('modal-start-url').textContent = `引导页: ${currentModalStartUrl}`;
  document.getElementById('modal-url').textContent = `MCP URL: ${row.mcp_url}`;
  switchLang('zh');
  document.getElementById('delivery-modal').style.display = 'flex';
}

function switchLang(lang) {
  CURRENT_MODAL_LANG = lang;
  document.getElementById('tab-zh').classList.toggle('active', lang === 'zh');
  document.getElementById('tab-en').classList.toggle('active', lang === 'en');
  if (CURRENT_MODAL_ROW) {
    document.getElementById('modal-text').value = lang === 'zh' ? CURRENT_MODAL_ROW.delivery_zh : CURRENT_MODAL_ROW.delivery_en;
  }
}

function closeModal() {
  document.getElementById('delivery-modal').style.display = 'none';
}

async function runDeploy() {
  const notify = document.getElementById('notify-after-deploy').checked;
  const notes = document.getElementById('update-notes').value.trim();
  await runOp('deploy', { notify_after_deploy: notify, update_notes: notes });
}

async function runNotifyUpdate() {
  const notes = document.getElementById('update-notes').value.trim();
  if (!confirm('确认向所有当前生效且已填邮箱的客户发送更新提醒邮件？')) return;
  await runOp('notify_update', { update_notes: notes });
}

async function runOp(task, extra={}) {
  try {
    await api('/api/ops/run', 'POST', { task, ...extra });
    document.getElementById('ops-card').style.display = 'block';
    document.getElementById('ops-title').textContent = `正在执行：${task}`;
    document.getElementById('ops-log').textContent = '启动中...\n';
    if (OPS_TIMER) clearInterval(OPS_TIMER);
    OPS_TIMER = setInterval(pollOps, 800);
  } catch (err) {
    alert(err.message);
  }
}

async function openMailModal() {
  try {
    const data = await api('/api/mail/config');
    const c = data.config;
    document.getElementById('mail-host').value = c.smtp_host || 'smtp.gmail.com';
    document.getElementById('mail-port').value = c.smtp_port || 465;
    document.getElementById('mail-user').value = c.username || '';
    document.getElementById('mail-pass').value = '';
    document.getElementById('mail-from-name').value = c.from_name || 'Job Seeker';
    document.getElementById('mail-reply-to').value = c.reply_to || '';
    document.getElementById('mail-status').textContent = c.has_password
      ? `当前已保存密码（${c.masked_password}），留空即保持不变。`
      : '尚未配置应用专用密码。';
    document.getElementById('mail-modal').style.display = 'flex';
  } catch (err) {
    alert('读取发信设置失败：' + err.message);
  }
}

function closeMailModal() {
  document.getElementById('mail-modal').style.display = 'none';
}

async function saveMailConfig() {
  try {
    const payload = {
      smtp_host: document.getElementById('mail-host').value.trim(),
      smtp_port: parseInt(document.getElementById('mail-port').value || '465', 10),
      username: document.getElementById('mail-user').value.trim(),
      password: document.getElementById('mail-pass').value,
      from_name: document.getElementById('mail-from-name').value.trim(),
      reply_to: document.getElementById('mail-reply-to').value.trim(),
      use_ssl: true,
    };
    await api('/api/mail/config', 'POST', payload);
    toast('发信设置已保存');
    closeMailModal();
  } catch (err) {
    alert('保存失败：' + err.message);
  }
}

async function sendTestMail() {
  const defaultTo = document.getElementById('mail-user').value.trim();
  const to = prompt('发送测试邮件到哪个邮箱？', defaultTo);
  if (!to) return;
  try {
    await api('/api/mail/test', 'POST', { to: to.trim() });
    toast('测试邮件发送成功');
  } catch (err) {
    alert('测试发送失败：' + err.message);
  }
}

async function pollOps() {
  try {
    const st = await api('/api/ops/status');
    const logEl = document.getElementById('ops-log');
    logEl.textContent = st.logs || '';
    logEl.scrollTop = logEl.scrollHeight;
    if (!st.running) {
      clearInterval(OPS_TIMER);
      OPS_TIMER = null;
      document.getElementById('ops-title').textContent = `任务完成：${st.task} (exit ${st.exit_code})`;
    }
  } catch (e) {}
}

loadKeys();
</script>
</body>
</html>
"""


class AdminHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw.strip() else {}

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            body = HTML_PAGE.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/keys":
            try:
                raw_keys = IssueClient.list_keys()
                rows = [_compute_key_row(k, meta) for k, meta in raw_keys.items()]
                rows.sort(key=lambda r: (r["owner"].lower(), r["api_key"]))
                self._send_json(HTTPStatus.OK, {"ok": True, "keys": rows})
            except BaseException as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        if path == "/api/ops/status":
            with _OPS_LOCK:
                snapshot = dict(_OPS_STATE)
            self._send_json(HTTPStatus.OK, snapshot)
            return

        if path == "/api/mail/config":
            self._send_json(HTTPStatus.OK, {"ok": True, "config": Mailer.public_mail_config()})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            body = self._read_json()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {exc}"})
            return

        if path == "/api/mail/config":
            try:
                Mailer.save_mail_config(body)
                self._send_json(HTTPStatus.OK, {"ok": True, "config": Mailer.public_mail_config()})
            except BaseException as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/mail/test":
            try:
                cfg = Mailer.load_mail_config()
                to_addr = str(body.get("to") or cfg.get("username") or "").strip()
                subj, txt_body, html_body, atts = Mailer.build_test_email()
                Mailer.send_email(
                    to_addr,
                    subj,
                    txt_body,
                    attachments=atts,
                    html_body=html_body,
                    config=cfg,
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "to": to_addr})
            except BaseException as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        if path == "/api/keys":
            try:
                owner = str(body.get("owner") or "").strip()
                days = int(body.get("days", 90))
                notes = str(body.get("notes") or "")
                send_email_flag = bool(body.get("send_email", False))
                created = IssueClient.issue_client(owner, days, notes=notes, build_zip=False)
                email_sent = False
                email_error = ""
                if send_email_flag and Mailer.is_valid_email(created["owner"]):
                    try:
                        Mailer.send_deploy_email(created["owner"], created["api_key"], created["expires"])
                        email_sent = True
                    except Exception as exc:
                        email_error = str(exc)
                elif send_email_flag and not Mailer.is_valid_email(created["owner"]):
                    email_error = "客户主字段不是有效邮箱，已跳过发信。"
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "client": created,
                        "email_sent": email_sent,
                        "email_error": email_error,
                    },
                )
            except BaseException as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        if path == "/api/keys/action":
            api_key = str(body.get("api_key") or "").strip()
            action = str(body.get("action") or "").strip()
            if not api_key:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Missing api_key"})
                return
            try:
                keys = IssueClient.list_keys()
                meta = keys.get(api_key)
                if meta is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Key not found"})
                    return
                if action == "renew":
                    days = int(body.get("days", 30))
                    IssueClient.renew_client(api_key, meta, days)
                    msg = f"已更新有效期（{'永久' if days <= 0 else f'{days} 天'}）"
                elif action == "toggle":
                    active = bool(body.get("active", True))
                    IssueClient.set_client_active(api_key, meta, active)
                    msg = "已启用" if active else "已停用"
                elif action == "notes":
                    IssueClient.update_client_notes(api_key, meta, str(body.get("notes") or ""))
                    msg = "已更新备注"
                elif action == "owner":
                    new_owner = str(body.get("owner") or "").strip()
                    if not new_owner:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "邮箱不能为空"})
                        return
                    IssueClient.update_client_owner(api_key, meta, new_owner)
                    msg = f"已更新客户邮箱为：{new_owner}"
                elif action == "send_deploy_email":
                    recipient = str(meta.get("owner") or "").strip()
                    if not Mailer.is_valid_email(recipient):
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"当前客户标识不是有效邮箱：{recipient!r}，请先点击「改邮箱」。"})
                        return
                    Mailer.send_deploy_email(recipient, api_key, str(meta.get("expires") or ""))
                    msg = f"已发送部署邮件至 {recipient}"
                elif action == "repack":
                    zp = IssueClient.build_client_zip(meta.get("owner") or "customer", api_key)
                    _open_path_in_os(zp, reveal=True)
                    msg = f"已生成压缩包：{zp.name}"
                elif action == "delete":
                    IssueClient.delete_key(api_key)
                    msg = "已删除客户"
                else:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Unknown action: {action}"})
                    return
                self._send_json(HTTPStatus.OK, {"ok": True, "message": msg})
            except BaseException as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        if path == "/api/ops/run":
            task = str(body.get("task") or "").strip()
            notify_after_deploy = bool(body.get("notify_after_deploy", False))
            update_notes = str(body.get("update_notes") or "").strip()
            with _OPS_LOCK:
                if _OPS_STATE["running"]:
                    self._send_json(HTTPStatus.CONFLICT, {"error": "已有后台任务正在运行，请稍候。"})
                    return
                _OPS_STATE["running"] = True
                _OPS_STATE["task"] = task
                _OPS_STATE["exit_code"] = None
                _OPS_STATE["logs"] = ""
            threading.Thread(
                target=_run_ops_task,
                args=(task,),
                kwargs={"notify_after_deploy": notify_after_deploy, "update_notes": update_notes},
                daemon=True,
            ).start()
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})


def start_server(host: str = "127.0.0.1", port: int = 8787) -> ThreadingHTTPServer:
    for candidate in (port, 0):
        try:
            return ThreadingHTTPServer((host, candidate), AdminHandler)
        except OSError:
            if candidate == 0:
                raise
    raise RuntimeError("Could not bind admin server")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Job Seeker local web admin console")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)

    server = start_server("127.0.0.1", args.port)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"Job Seeker 后台控制台已启动：{url}")
    print("按 Ctrl+C 退出。")
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止控制台。")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
