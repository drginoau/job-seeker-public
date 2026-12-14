"""Zero-friction multi-agent onboarding: personal /start page, Mac/Win auto-setup scripts, and client zip builder."""

from __future__ import annotations

import html
import io
import json
import re
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CLIENT_DIR = REPO_ROOT / "Client"

DEFAULT_BASE_URL = "https://job-seeker.example.com"
PLACEHOLDER_MCP_URL = f"{DEFAULT_BASE_URL}/mcp?api_key=YOUR_API_KEY"
PLACEHOLDER_START_URL = f"{DEFAULT_BASE_URL}/start?api_key=YOUR_API_KEY"
PLACEHOLDER_DOWNLOAD_URL = f"{DEFAULT_BASE_URL}/download/client.zip?api_key=YOUR_API_KEY"

SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9._-]+$")

STARTUP_PROMPT_ZH = (
    '请调用 job-seeker MCP 的 whoami 和 get_prompt(target="readme")，然后按指引帮我初始化 job seeker。'
)
STARTUP_PROMPT_EN = (
    'Please call whoami and get_prompt(target="readme") on the job-seeker MCP server, '
    "then initialize job seeker following the instructions."
)


def validate_api_key(api_key: str) -> str:
    key = (api_key or "").strip()
    if not key or not SAFE_KEY_RE.match(key):
        raise ValueError("Invalid API key format.")
    return key


def normalize_base_url(base_url: str | None) -> str:
    url = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    return url or DEFAULT_BASE_URL


def mcp_url(api_key: str, base_url: str | None = None) -> str:
    key = validate_api_key(api_key)
    return f"{normalize_base_url(base_url)}/mcp?api_key={key}"


def start_url(api_key: str, base_url: str | None = None) -> str:
    key = validate_api_key(api_key)
    return f"{normalize_base_url(base_url)}/start?api_key={key}"


def build_client_zip_bytes(
    owner: str,
    api_key: str,
    base_url: str | None = None,
) -> bytes:
    """Build the customer zip in memory with project-level MCP configs and 1-click setup."""
    key = validate_api_key(api_key)
    base = normalize_base_url(base_url)
    personal_url = mcp_url(key, base)
    personal_start = start_url(key, base)
    personal_download = f"{base}/download/client.zip?api_key={key}"

    mcp_json = json.dumps(
        {
            "mcpServers": {
                "job-seeker": {
                    "type": "http",
                    "url": personal_url,
                }
            }
        },
        ensure_ascii=False,
        indent=2,
    ) + "\n"

    cursor_mcp_json = json.dumps(
        {
            "mcpServers": {
                "job-seeker": {
                    "url": personal_url,
                }
            }
        },
        ensure_ascii=False,
        indent=2,
    ) + "\n"

    gemini_settings_json = json.dumps(
        {
            "mcpServers": {
                "job-seeker": {
                    "httpUrl": personal_url,
                }
            }
        },
        ensure_ascii=False,
        indent=2,
    ) + "\n"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if CLIENT_DIR.is_dir():
            for p in sorted(CLIENT_DIR.rglob("*")):
                if not p.is_file():
                    continue
                rel = p.relative_to(CLIENT_DIR)
                if any(part in {"__pycache__", ".DS_Store"} for part in rel.parts):
                    continue
                arcname = f"Job Seeker/{rel.as_posix()}"
                if rel.as_posix() == ".mcp.json":
                    zf.writestr(arcname, mcp_json.encode("utf-8"))
                else:
                    zf.write(p, arcname=arcname)
        else:
            zf.writestr("Job Seeker/.mcp.json", mcp_json.encode("utf-8"))

        zf.writestr("Job Seeker/.cursor/mcp.json", cursor_mcp_json.encode("utf-8"))
        zf.writestr("Job Seeker/.gemini/settings.json", gemini_settings_json.encode("utf-8"))

        for inst_name in ("Installation and Update CN.md", "Installation and Update EN.md"):
            inst_path = REPO_ROOT / inst_name
            if inst_path.is_file():
                content = (
                    inst_path.read_text(encoding="utf-8")
                    .replace(PLACEHOLDER_MCP_URL, personal_url)
                    .replace(PLACEHOLDER_START_URL, personal_start)
                    .replace(PLACEHOLDER_DOWNLOAD_URL, personal_download)
                    .replace("YOUR_API_KEY", key)
                )
                zf.writestr(f"Job Seeker/{inst_name}", content.encode("utf-8"))

        start_html = _render_redirect_html(personal_start, owner)
        zf.writestr("Job Seeker/Start Here.html", start_html.encode("utf-8"))

        mac_cmd = (
            "#!/bin/bash\n"
            f'curl -fsSL "{base}/setup/mac?api_key={key}" | bash\n'
            'echo ""\n'
            'read -n 1 -s -r -p "Press any key to close / 按任意键关闭..."\n'
            'echo ""\n'
        )
        mac_info = zipfile.ZipInfo("Job Seeker/Setup Mac.command")
        mac_info.external_attr = (0o100755 & 0xFFFF) << 16
        zf.writestr(mac_info, mac_cmd.encode("utf-8"))

        win_bat = (
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"
            f'powershell -NoProfile -ExecutionPolicy Bypass -Command "irm \'{base}/setup/win?api_key={key}\' | iex"\r\n'
            "pause\r\n"
        )
        zf.writestr("Job Seeker/Setup Windows.bat", win_bat.encode("utf-8"))

    return buf.getvalue()


def _render_redirect_html(personal_start: str, owner: str) -> str:
    safe_url = html.escape(personal_start, quote=True)
    safe_owner = html.escape(owner or "Customer")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="0;url={safe_url}">
<title>Job Seeker Setup - {safe_owner}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #0f172a; color: #f1f5f9;
         display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; }}
  .box {{ text-align: center; padding: 32px; background: #1e293b; border-radius: 14px; border: 1px solid #334155; }}
  a {{ color: #38bdf8; font-weight: 600; }}
</style>
</head>
<body>
  <div class="box">
    <h2>Job Seeker</h2>
    <p>正在打开你的专属安装引导页 / Opening your personal setup page...</p>
    <p><a href="{safe_url}">点击这里继续 / Click here to continue</a></p>
  </div>
</body>
</html>
"""


def render_mac_setup_script(
    api_key: str,
    owner: str = "Customer",
    base_url: str | None = None,
) -> str:
    """Return a zero-dependency bash + JXA script for macOS."""
    key = validate_api_key(api_key)
    base = normalize_base_url(base_url)
    personal_url = mcp_url(key, base)
    safe_owner = re.sub(r"[\r\n\"'`$]", "", owner or "Customer")

    return f"""#!/bin/bash
set -euo pipefail

export JOB_SEEKER_KEY="{key}"
export JOB_SEEKER_BASE="{base}"
export JOB_SEEKER_URL="{personal_url}"
export JOB_SEEKER_OWNER="{safe_owner}"
export JOB_SEEKER_CWD="$(pwd)"

echo "=============================================="
echo "   Job Seeker 一键配置向导 (macOS)"
echo "   客户 / Owner: $JOB_SEEKER_OWNER"
echo "=============================================="
echo ""

echo "[1/4] 正在验证云端 MCP 连接..."
HTTP_CODE="$(curl -sS -o /dev/null -w "%{{http_code}}" -X POST "$JOB_SEEKER_URL" \\
  -H "Content-Type: application/json" \\
  -H "Accept: application/json, text/event-stream" \\
  -d '{{"jsonrpc":"2.0","id":1,"method":"initialize","params":{{"protocolVersion":"2025-03-26","capabilities":{{}},"clientInfo":{{"name":"setup","version":"1.0"}}}}}}')"

if [ "$HTTP_CODE" != "200" ]; then
  echo "❌ 云端连接失败 (HTTP $HTTP_CODE)，请确认激活码是否有效或网络是否通畅。"
  exit 1
fi
echo "✅ 云端 MCP 连接正常！"

echo "[2/4] 正在扫描并配置本机 AI 客户端..."
/usr/bin/osascript -l JavaScript <<'JXA_EOF'
ObjC.import('Foundation');
ObjC.import('stdlib');

function getenv(name) {{
  var val = $.getenv(name);
  return val ? ObjC.unwrap(val) : '';
}}

var fm = $.NSFileManager.defaultManager;
var home = getenv('HOME');
var mcpUrl = getenv('JOB_SEEKER_URL');
var cwd = getenv('JOB_SEEKER_CWD');

function exists(p) {{
  return fm.fileExistsAtPath(p);
}}

function ensureDir(p) {{
  fm.createDirectoryAtPathWithIntermediateDirectoriesAttributesError(p, true, $(), $());
}}

function readText(p) {{
  if (!exists(p)) return '';
  var s = $.NSString.stringWithContentsOfFileEncodingError(p, $.NSUTF8StringEncoding, $());
  return s ? ObjC.unwrap(s) : '';
}}

function writeText(p, text) {{
  var parent = $(p).stringByDeletingLastPathComponent.js;
  ensureDir(parent);
  var ns = $.NSString.stringWithString(text);
  ns.writeToFileAtomicallyEncodingError(p, true, $.NSUTF8StringEncoding, $());
}}

function mergeJsonMcp(path, entry, rootKey) {{
  rootKey = rootKey || 'mcpServers';
  var obj = {{}};
  var raw = readText(path);
  if (raw.trim()) {{
    try {{ obj = JSON.parse(raw); }} catch (e) {{ obj = {{}}; }}
  }}
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) obj = {{}};
  if (!obj[rootKey] || typeof obj[rootKey] !== 'object') obj[rootKey] = {{}};
  delete obj[rootKey]['Job Seeker'];
  obj[rootKey]['job-seeker'] = entry;
  writeText(path, JSON.stringify(obj, null, 2) + '\\n');
}}

function removeDir(p) {{
  if (exists(p)) {{
    fm.removeItemAtPathError(p, $());
  }}
}}

function updateToml(path, url) {{
  var raw = readText(path);
  var lines = raw ? raw.split(/\\r?\\n/) : [];
  var out = [];
  var skip = false;
  for (var i = 0; i < lines.length; i++) {{
    var line = lines[i];
    var trimmed = line.trim();
    if (/^\\[mcp_servers\\./.test(trimmed)) {{
      if (/^\\[mcp_servers\\.("Job Seeker"|job-seeker|job_seeker)\\]$/i.test(trimmed)) {{
        skip = true;
        continue;
      }} else {{
        skip = false;
      }}
    }} else if (/^\\[/.test(trimmed)) {{
      skip = false;
    }}
    if (!skip) out.push(line);
  }}
  while (out.length && out[out.length - 1].trim() === '') out.pop();
  if (out.length) out.push('');
  out.push('[mcp_servers.job-seeker]');
  out.push('url = "' + url + '"');
  writeText(path, out.join('\\n') + '\\n');
}}

var configured = [];

// 1. Antigravity
if (exists(home + '/.gemini') || exists('/Applications/Antigravity.app')) {{
  mergeJsonMcp(home + '/.gemini/config/mcp_config.json', {{ url: mcpUrl }});
  removeDir(home + '/.gemini/antigravity/mcp/Job Seeker');
  configured.push('Antigravity');
}}

// 2. Gemini CLI
if (exists(home + '/.gemini/settings.json') || exists('/opt/homebrew/bin/gemini') || exists('/usr/local/bin/gemini')) {{
  mergeJsonMcp(home + '/.gemini/settings.json', {{ httpUrl: mcpUrl }});
  configured.push('Gemini CLI');
}}

// 3. Cursor
if (exists(home + '/.cursor') || exists('/Applications/Cursor.app')) {{
  mergeJsonMcp(home + '/.cursor/mcp.json', {{ url: mcpUrl }});
  configured.push('Cursor');
}}

// 4. Claude Desktop / Claude Code fallback JSON
if (exists(home + '/Library/Application Support/Claude')) {{
  mergeJsonMcp(home + '/Library/Application Support/Claude/claude_desktop_config.json', {{ type: 'http', url: mcpUrl }});
  configured.push('Claude Desktop');
}}
if (exists(home + '/.claude.json')) {{
  mergeJsonMcp(home + '/.claude.json', {{ type: 'http', url: mcpUrl }});
  configured.push('Claude Code (~/.claude.json)');
}}

// 5. Codex
if (exists(home + '/.codex') || exists('/Applications/Codex.app') || exists('/opt/homebrew/bin/codex')) {{
  updateToml(home + '/.codex/config.toml', mcpUrl);
  configured.push('Codex');
}}

// 6. Grok CLI
if (exists(home + '/.grok') || exists('/opt/homebrew/bin/grok') || exists('/usr/local/bin/grok')) {{
  updateToml(home + '/.grok/config.toml', mcpUrl);
  configured.push('Grok CLI');
}}

// Default Antigravity config even if installed elsewhere
if (configured.length === 0) {{
  mergeJsonMcp(home + '/.gemini/config/mcp_config.json', {{ url: mcpUrl }});
  configured.push('Antigravity (default)');
}}

// Refresh local project configs if running inside a Job Seeker folder
if (exists(cwd + '/AGENTS.md') && exists(cwd + '/.mcp.json')) {{
  mergeJsonMcp(cwd + '/.mcp.json', {{ type: 'http', url: mcpUrl }});
  mergeJsonMcp(cwd + '/.cursor/mcp.json', {{ url: mcpUrl }});
  mergeJsonMcp(cwd + '/.gemini/settings.json', {{ httpUrl: mcpUrl }});
}}

console.log('已自动配置: ' + configured.join(', '));
JXA_EOF

if command -v claude >/dev/null 2>&1; then
  claude mcp remove "Job Seeker" >/dev/null 2>&1 || true
  claude mcp remove job-seeker -s user >/dev/null 2>&1 || true
  claude mcp add --scope user --transport http job-seeker "$JOB_SEEKER_URL" >/dev/null 2>&1 && echo "✅ Claude Code CLI 已配置" || true
fi

if command -v grok >/dev/null 2>&1; then
  grok mcp add job-seeker -t http -u "$JOB_SEEKER_URL" >/dev/null 2>&1 && echo "✅ Grok CLI 已配置" || true
fi

echo "[3/4] 正在检查工作区文件夹..."
if [ -f "$JOB_SEEKER_CWD/AGENTS.md" ] && [ -f "$JOB_SEEKER_CWD/.mcp.json" ]; then
  TARGET_DIR="$JOB_SEEKER_CWD"
  echo "✅ 当前目录已是工作区：$TARGET_DIR"
else
  TARGET_DIR="$HOME/Desktop/Job Seeker"
  TMP_ZIP="$(mktemp /tmp/jobseeker_XXXXXX.zip)"
  TMP_DIR="$(mktemp -d /tmp/jobseeker_unzip_XXXXXX)"
  curl -fsSL "$JOB_SEEKER_BASE/download/client.zip?api_key=$JOB_SEEKER_KEY" -o "$TMP_ZIP"
  ditto -xk "$TMP_ZIP" "$TMP_DIR"
  mkdir -p "$TARGET_DIR"
  for item in ".mcp.json" ".cursor" ".gemini" "AGENTS.md" "CLAUDE.md" "README.md" "Installation CN.md" "Installation EN.md" "Start Here.html" "Setup Mac.command" "Setup Windows.bat"; do
    if [ -e "$TMP_DIR/Job Seeker/$item" ]; then
      rm -rf "$TARGET_DIR/$item"
      cp -R "$TMP_DIR/Job Seeker/$item" "$TARGET_DIR/$item"
    fi
  done
  if [ ! -d "$TARGET_DIR/Profile" ] && [ -d "$TMP_DIR/Job Seeker/Profile" ]; then
    cp -R "$TMP_DIR/Job Seeker/Profile" "$TARGET_DIR/Profile"
  fi
  rm -rf "$TMP_ZIP" "$TMP_DIR"
  echo "✅ 工作区已准备就绪：$TARGET_DIR"
fi

echo "[4/4] 收尾检查..."
PROMPT_ZH='{STARTUP_PROMPT_ZH}'
printf '%s' "$PROMPT_ZH" | pbcopy 2>/dev/null || true

RUNNING_APPS="$(pgrep -fi "Antigravity|Cursor|Claude|Codex" || true)"
echo ""
echo "=============================================="
echo "🎉 全部配置完成！"
echo "工作区目录：$TARGET_DIR"
echo "启动语已自动复制到剪贴板（直接粘贴发送即可）："
echo "  $PROMPT_ZH"
if [ -n "$RUNNING_APPS" ]; then
  echo ""
  echo "⚠️  检测到你的 AI 客户端当前正在运行："
  echo "   请务必先按 ⌘Q 完全退出并重新打开软件，再新开对话粘贴启动语！"
fi
echo "=============================================="
"""


def render_win_setup_script(
    api_key: str,
    owner: str = "Customer",
    base_url: str | None = None,
) -> str:
    """Return a zero-dependency PowerShell script for Windows."""
    key = validate_api_key(api_key)
    base = normalize_base_url(base_url)
    personal_url = mcp_url(key, base)
    safe_owner = re.sub(r"[\r\n\"'`$]", "", owner or "Customer")

    return f"""$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Key = "{key}"
$Base = "{base}"
$McpUrl = "{personal_url}"
$Owner = "{safe_owner}"
$Cwd = (Get-Location).Path

Write-Host "=============================================="
Write-Host "   Job Seeker Auto Setup (Windows)"
Write-Host "   Owner: $Owner"
Write-Host "=============================================="
Write-Host ""

Write-Host "[1/4] Testing cloud MCP connection..."
$body = '{{"jsonrpc":"2.0","id":1,"method":"initialize","params":{{"protocolVersion":"2025-03-26","capabilities":{{}},"clientInfo":{{"name":"setup","version":"1.0"}}}}}}'
try {{
    $resp = Invoke-WebRequest -Uri $McpUrl -Method Post -ContentType "application/json" -Headers @{{"Accept"="application/json, text/event-stream"}} -Body $body -UseBasicParsing
    if ($resp.StatusCode -ne 200) {{ throw "HTTP $($resp.StatusCode)" }}
}} catch {{
    Write-Host "Failed to connect to cloud MCP: $_" -ForegroundColor Red
    exit 1
}}
Write-Host "Cloud MCP connection OK." -ForegroundColor Green

function Merge-JsonMcp($Path, $Entry) {{
    $parent = Split-Path -Parent $Path
    if (-not (Test-Path $parent)) {{ New-Item -ItemType Directory -Path $parent -Force | Out-Null }}
    $obj = @{{}}
    if (Test-Path $Path) {{
        try {{
            $parsed = Get-Content -Path $Path -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($parsed) {{
                $obj = @{{}}
                $parsed.PSObject.Properties | ForEach-Object {{ $obj[$_.Name] = $_.Value }}
            }}
        }} catch {{ $obj = @{{}} }}
    }}
    $servers = @{{}}
    if ($obj.ContainsKey("mcpServers") -and $obj["mcpServers"]) {{
        $obj["mcpServers"].PSObject.Properties | ForEach-Object {{
            if ($_.Name -ne "Job Seeker") {{ $servers[$_.Name] = $_.Value }}
        }}
    }}
    $servers["job-seeker"] = $Entry
    $obj["mcpServers"] = $servers
    $json = $obj | ConvertTo-Json -Depth 10
    [System.IO.File]::WriteAllText($Path, $json + "`n", [System.Text.UTF8Encoding]::new($false))
}}

function Update-Toml($Path, $Url) {{
    $parent = Split-Path -Parent $Path
    if (-not (Test-Path $parent)) {{ New-Item -ItemType Directory -Path $parent -Force | Out-Null }}
    $lines = if (Test-Path $Path) {{ Get-Content -Path $Path -Encoding UTF8 }} else {{ @() }}
    $out = New-Object System.Collections.Generic.List[string]
    $skip = $false
    foreach ($line in $lines) {{
        $t = $line.Trim()
        if ($t -match '^\\[mcp_servers\\.') {{
            if ($t -match '^\\[mcp_servers\\.("Job Seeker"|job-seeker|job_seeker)\\]$') {{
                $skip = $true
                continue
            }} else {{
                $skip = $false
            }}
        }} elseif ($t -match '^\\[') {{
            $skip = $false
        }}
        if (-not $skip) {{ $out.Add($line) }}
    }}
    if ($out.Count -gt 0 -and $out[$out.Count - 1].Trim() -ne "") {{ $out.Add("") }}
    $out.Add("[mcp_servers.job-seeker]")
    $out.Add('url = "' + $Url + '"')
    [System.IO.File]::WriteAllLines($Path, $out, [System.Text.UTF8Encoding]::new($false))
}}

Write-Host "[2/4] Configuring detected AI clients..."
$Configured = New-Object System.Collections.Generic.List[string]
$HomeDir = $env:USERPROFILE

if ((Test-Path "$HomeDir\\.gemini") -or (Test-Path "$env:LOCALAPPDATA\\Programs\\Antigravity")) {{
    Merge-JsonMcp "$HomeDir\\.gemini\\config\\mcp_config.json" @{{ url = $McpUrl }}
    $stale = "$HomeDir\\.gemini\\antigravity\\mcp\\Job Seeker"
    if (Test-Path $stale) {{ Remove-Item -Recurse -Force $stale }}
    $Configured.Add("Antigravity")
}}
if ((Test-Path "$HomeDir\\.gemini\\settings.json") -or (Get-Command gemini -ErrorAction SilentlyContinue)) {{
    Merge-JsonMcp "$HomeDir\\.gemini\\settings.json" @{{ httpUrl = $McpUrl }}
    $Configured.Add("Gemini CLI")
}}
if ((Test-Path "$HomeDir\\.cursor") -or (Test-Path "$env:LOCALAPPDATA\\Programs\\cursor")) {{
    Merge-JsonMcp "$HomeDir\\.cursor\\mcp.json" @{{ url = $McpUrl }}
    $Configured.Add("Cursor")
}}
if (Test-Path "$env:APPDATA\\Claude") {{
    Merge-JsonMcp "$env:APPDATA\\Claude\\claude_desktop_config.json" @{{ type = "http"; url = $McpUrl }}
    $Configured.Add("Claude Desktop")
}}
if (Test-Path "$HomeDir\\.claude.json") {{
    Merge-JsonMcp "$HomeDir\\.claude.json" @{{ type = "http"; url = $McpUrl }}
    $Configured.Add("Claude Code")
}}
if ((Test-Path "$HomeDir\\.codex") -or (Get-Command codex -ErrorAction SilentlyContinue)) {{
    Update-Toml "$HomeDir\\.codex\\config.toml" $McpUrl
    $Configured.Add("Codex")
}}
if ((Test-Path "$HomeDir\\.grok") -or (Get-Command grok -ErrorAction SilentlyContinue)) {{
    Update-Toml "$HomeDir\\.grok\\config.toml" $McpUrl
    $Configured.Add("Grok CLI")
}}
if ($Configured.Count -eq 0) {{
    Merge-JsonMcp "$HomeDir\\.gemini\\config\\mcp_config.json" @{{ url = $McpUrl }}
    $Configured.Add("Antigravity (default)")
}}
if (Get-Command claude -ErrorAction SilentlyContinue) {{
    try {{ claude mcp remove "Job Seeker" 2>$null | Out-Null }} catch {{}}
    try {{ claude mcp remove job-seeker -s user 2>$null | Out-Null }} catch {{}}
    try {{ claude mcp add --scope user --transport http job-seeker $McpUrl 2>$null | Out-Null }} catch {{}}
}}
Write-Host ("Configured: " + ($Configured -join ", "))

Write-Host "[3/4] Checking workspace folder..."
if ((Test-Path "$Cwd\\AGENTS.md") -and (Test-Path "$Cwd\\.mcp.json")) {{
    $TargetDir = $Cwd
    Merge-JsonMcp "$TargetDir\\.mcp.json" @{{ type = "http"; url = $McpUrl }}
    Merge-JsonMcp "$TargetDir\\.cursor\\mcp.json" @{{ url = $McpUrl }}
    Merge-JsonMcp "$TargetDir\\.gemini\\settings.json" @{{ httpUrl = $McpUrl }}
}} else {{
    $TargetDir = "$HomeDir\\Desktop\\Job Seeker"
    $tmpZip = Join-Path $env:TEMP ("jobseeker_" + [guid]::NewGuid().ToString("N") + ".zip")
    $tmpDir = Join-Path $env:TEMP ("jobseeker_ext_" + [guid]::NewGuid().ToString("N"))
    Invoke-WebRequest -Uri "$Base/download/client.zip?api_key=$Key" -OutFile $tmpZip -UseBasicParsing
    Expand-Archive -Path $tmpZip -DestinationPath $tmpDir -Force
    if (-not (Test-Path $TargetDir)) {{ New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null }}
    $srcRoot = Join-Path $tmpDir "Job Seeker"
    foreach ($item in @(".mcp.json", ".cursor", ".gemini", "AGENTS.md", "CLAUDE.md", "README.md", "Installation CN.md", "Installation EN.md", "Start Here.html", "Setup Mac.command", "Setup Windows.bat")) {{
        $src = Join-Path $srcRoot $item
        $dst = Join-Path $TargetDir $item
        if (Test-Path $src) {{
            if (Test-Path $dst) {{ Remove-Item -Recurse -Force $dst }}
            Copy-Item -Recurse -Force $src $dst
        }}
    }}
    if (-not (Test-Path (Join-Path $TargetDir "Profile")) -and (Test-Path (Join-Path $srcRoot "Profile"))) {{
        Copy-Item -Recurse -Force (Join-Path $srcRoot "Profile") (Join-Path $TargetDir "Profile")
    }}
    Remove-Item -Force $tmpZip
    Remove-Item -Recurse -Force $tmpDir
}}
Write-Host "Workspace ready: $TargetDir"

Write-Host "[4/4] Finalizing..."
$PromptZh = '{STARTUP_PROMPT_ZH}'
try {{ Set-Clipboard -Value $PromptZh }} catch {{}}
$running = Get-Process | Where-Object {{ $_.ProcessName -match "Antigravity|Cursor|Claude|Codex" }}
Write-Host ""
Write-Host "=============================================="
Write-Host "Setup complete! Workspace: $TargetDir"
Write-Host "Startup prompt copied to clipboard:"
Write-Host "  $PromptZh"
if ($running) {{
    Write-Host ""
    Write-Host "NOTE: Detected running AI app(s). Please fully quit and reopen before starting a new chat!" -ForegroundColor Yellow
}}
Write-Host "=============================================="
"""


def render_start_page(
    api_key: str,
    owner: str = "Customer",
    expires: str = "",
    base_url: str | None = None,
    lang: str = "zh",
) -> str:
    """Render the personal interactive /start onboarding page."""
    key = validate_api_key(api_key)
    base = normalize_base_url(base_url)
    personal_url = mcp_url(key, base)
    mac_cmd = f'curl -fsSL "{base}/setup/mac?api_key={key}" | bash'
    win_cmd = f'irm "{base}/setup/win?api_key={key}" | iex'
    zip_url = f"{base}/download/client.zip?api_key={key}"

    safe_owner = html.escape(owner or "Customer")
    safe_exp_zh = html.escape(expires or "永久有效")
    safe_exp_en = html.escape(expires or "Never expires")
    init_lang = "en" if (lang or "").lower().startswith("en") else "zh"

    data_json = json.dumps(
        {
            "mcpUrl": personal_url,
            "macCmd": mac_cmd,
            "winCmd": win_cmd,
            "zipUrl": zip_url,
            "promptZh": STARTUP_PROMPT_ZH,
            "promptEn": STARTUP_PROMPT_EN,
            "owner": owner or "Customer",
            "expZh": expires or "永久有效",
            "expEn": expires or "Never expires",
            "initLang": init_lang,
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c").replace(">", "\\u003e")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Job Seeker · 专属安装引导</title>
<style>
  :root {{
    --bg: #0b1120; --panel: #151e32; --panel2: #0f172a; --border: #2b3954;
    --text: #f1f5f9; --muted: #94a3b8; --accent: #38bdf8; --accent2: #0284c7; --ok: #22c55e;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
         background: var(--bg); color: var(--text); line-height: 1.55; }}
  .wrap {{ max-width: 920px; margin: 0 auto; padding: 28px 18px 64px; }}
  .top {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 22px; }}
  .badge {{ display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px;
            background: rgba(34,197,94,.16); color: #86efac; font-size: 12px; font-weight: 600; }}
  h1 {{ margin: 0 0 4px; font-size: 24px; }}
  .muted {{ color: var(--muted); font-size: 13px; }}
  .lang-btn {{ background: var(--panel); color: var(--text); border: 1px solid var(--border);
               padding: 6px 12px; border-radius: 8px; cursor: pointer; font-size: 13px; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 20px; }}
  .agent-card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
                 padding: 14px 12px; cursor: pointer; text-align: left; color: var(--text);
                 transition: border-color .15s, transform .12s, background .15s; }}
  .agent-card:hover {{ border-color: var(--accent); transform: translateY(-1px); }}
  .agent-card.active {{ border-color: var(--accent); background: #192642; box-shadow: 0 0 0 1px var(--accent); }}
  .agent-card .title {{ font-weight: 700; font-size: 14px; margin-bottom: 3px; }}
  .agent-card .tag {{ font-size: 11px; color: var(--muted); }}
  .panel {{ background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 20px; }}
  .step {{ margin-bottom: 18px; padding-bottom: 16px; border-bottom: 1px solid var(--border); }}
  .step:last-child {{ margin-bottom: 0; padding-bottom: 0; border-bottom: none; }}
  .step h3 {{ margin: 0 0 8px; font-size: 15px; }}
  .code-box {{ display: flex; gap: 8px; align-items: center; background: var(--panel2); border: 1px solid var(--border);
               border-radius: 9px; padding: 10px 12px; margin-top: 6px; }}
  .code-box code {{ flex: 1; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
                    word-break: break-all; color: #e2e8f0; }}
  button.btn {{ background: var(--accent2); border: none; color: #fff; padding: 7px 13px; border-radius: 7px;
                cursor: pointer; font-size: 12px; font-weight: 600; white-space: nowrap; }}
  button.btn:hover {{ background: var(--accent); color: #0b1120; }}
  button.ghost {{ background: var(--panel2); border: 1px solid var(--border); color: var(--text); }}
  a.btn-link {{ display: inline-block; text-decoration: none; background: var(--panel2); border: 1px solid var(--border);
                color: var(--text); padding: 7px 13px; border-radius: 7px; font-size: 12px; font-weight: 600; }}
  a.btn-link:hover {{ border-color: var(--accent); }}
  .warn {{ background: rgba(245,158,11,.13); border: 1px solid rgba(245,158,11,.4); color: #fde68a;
           padding: 10px 12px; border-radius: 9px; font-size: 13px; margin-top: 10px; }}
  .toast {{ position: fixed; right: 20px; bottom: 20px; background: var(--accent); color: #0b1120;
            padding: 9px 15px; border-radius: 8px; font-weight: 700; display: none; }}
  @media (max-width: 720px) {{ .grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div>
      <h1 id="hdr-title">Job Seeker · 专属接入向导</h1>
      <div class="muted">
        <span id="hdr-owner">{safe_owner}</span> · <span id="hdr-exp">{safe_exp_zh}</span>
        <span class="badge" style="margin-left:8px;">● <span id="hdr-status">已激活</span></span>
      </div>
    </div>
    <div style="display:flex;gap:8px;align-items:center;">
      <a class="btn-link" href="{html.escape(zip_url, quote=True)}" id="btn-zip">下载工作区压缩包 (.zip)</a>
      <button class="lang-btn" onclick="toggleLang()" id="btn-lang">English</button>
    </div>
  </div>

  <div class="muted" style="margin-bottom:10px;" id="pick-hint">请选择你正在使用的 AI 工具（点击即可查看极简 2 步接入）：</div>
  <div class="grid" id="agent-grid"></div>
  <div class="panel" id="detail-panel"></div>
</div>
<div class="toast" id="toast"></div>

<script>
const CFG = {data_json};
let LANG = CFG.initLang;
let SELECTED = 'antigravity';

const AGENTS = [
  {{ id: 'antigravity', name: 'Antigravity', tagZh: '推荐 · 自动脚本', tagEn: 'Recommended · Auto Setup', type: 'local',
     warnZh: '若 Antigravity 当前已打开，跑完命令后请务必按 ⌘Q 完全退出并重开，再新开对话。',
     warnEn: 'If Antigravity is already open, fully quit (Cmd+Q) and reopen it before starting a new chat.' }},
  {{ id: 'claude_code', name: 'Claude Code', tagZh: '推荐 · 自动脚本/解压即用', tagEn: 'Recommended · Auto / Unzip', type: 'local',
     warnZh: '也支持直接下载压缩包，用 Claude Code 打开文件夹并允许 .mcp.json。',
     warnEn: 'Or download the zip, open the folder in Claude Code, and allow .mcp.json.' }},
  {{ id: 'cursor', name: 'Cursor', tagZh: '推荐 · 自动脚本/解压即用', tagEn: 'Recommended · Auto / Unzip', type: 'local',
     warnZh: '已内置 .cursor/mcp.json；修改全局配置后请重启 Cursor。',
     warnEn: 'Includes .cursor/mcp.json; restart Cursor if updating global config.' }},
  {{ id: 'codex', name: 'ChatGPT / Codex', tagZh: 'Desktop / CLI / 网页', tagEn: 'Desktop / CLI / Web', type: 'hybrid',
     stepsZh: ['Codex 本地/CLI 用户可直接跑下方一键脚本；', 'ChatGPT Desktop / 网页版：Settings → Features 打开 Developer mode → Connectors → + Add Custom Connector，名称填 job-seeker，粘贴下方专属 MCP 链接。'],
     stepsEn: ['For local Codex CLI, run the 1-click setup command below;', 'For ChatGPT Desktop / Web: Settings -> Features -> enable Developer mode -> Connectors -> + Add Custom Connector, name it job-seeker, and paste the MCP URL below.'] }},
  {{ id: 'claude_desktop', name: 'Claude Desktop', tagZh: 'Connectors 连接器', tagEn: 'Connectors', type: 'connector',
     stepsZh: ['打开 Claude Desktop → Settings → Connectors → Add custom connector', '名称填 job-seeker，粘贴下方专属 MCP 链接并保存（或直接跑下方一键脚本写入本机配置后重启软件）。'],
     stepsEn: ['Open Claude Desktop -> Settings -> Connectors -> Add custom connector', 'Name it job-seeker, paste the MCP URL below, and save (or run the 1-click setup script and restart Claude).'] }},
  {{ id: 'gemini_cli', name: 'Gemini CLI', tagZh: '推荐 · 自动脚本/解压即用', tagEn: 'Recommended · Auto / Unzip', type: 'local',
     warnZh: '压缩包内已内置 .gemini/settings.json，打开文件夹即可用。',
     warnEn: 'Includes .gemini/settings.json inside the zip for instant project discovery.' }},
  {{ id: 'grok', name: 'xAI Grok', tagZh: 'Grok CLI / Grok Bot', tagEn: 'Grok CLI / Grok Bot', type: 'hybrid',
     stepsZh: ['Grok CLI 用户可直接跑下方一键脚本；', 'Grok Bot：打开 Connect apps → Add a custom connector，名称填 job-seeker，粘贴下方专属 MCP 链接。'],
     stepsEn: ['For Grok CLI, run the 1-click setup command below;', 'For Grok Bot: open Connect apps -> Add a custom connector, name it job-seeker, and paste the MCP URL below.'] }},
  {{ id: 'muse', name: 'Meta AI Muse', tagZh: '云端代理', tagEn: 'Cloud Agent', type: 'connector',
     stepsZh: ['打开 Muse → Settings → Connectors → Add Custom Connector，名称填 job-seeker，粘贴下方专属 MCP 链接。', '提示：Muse 运行在安全云端虚拟机中，生成的 PDF 与进度表请直接从对话/工作区下载。'],
     stepsEn: ['Open Muse -> Settings -> Connectors -> Add Custom Connector, name it job-seeker, and paste the MCP URL below.', 'Note: Muse runs in a Secure Cloud VM—download generated PDFs and tracker directly from chat.'] }}
];

function toast(msg) {{
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.style.display = 'block';
  setTimeout(() => el.style.display = 'none', 2000);
}}

function copyText(txt) {{
  navigator.clipboard.writeText(txt).then(() => toast(LANG === 'zh' ? '已复制' : 'Copied'));
}}

function esc(s) {{
  return String(s || '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
}}

function toggleLang() {{
  LANG = LANG === 'zh' ? 'en' : 'zh';
  render();
}}

function selectAgent(id) {{
  SELECTED = id;
  render();
}}

function render() {{
  const zh = LANG === 'zh';
  document.getElementById('hdr-title').textContent = zh ? 'Job Seeker · 专属接入向导' : 'Job Seeker · Personal Setup Guide';
  document.getElementById('hdr-exp').textContent = zh ? ('有效期：' + CFG.expZh) : ('Valid until: ' + CFG.expEn);
  document.getElementById('hdr-status').textContent = zh ? '已激活' : 'Active';
  document.getElementById('btn-zip').textContent = zh ? '下载工作区压缩包 (.zip)' : 'Download Workspace (.zip)';
  document.getElementById('btn-lang').textContent = zh ? 'English' : '中文';
  document.getElementById('pick-hint').textContent = zh
    ? '请选择你正在使用的 AI 工具（点击即可查看极简 2 步接入）：'
    : 'Select your AI client for a 2-step setup:';

  document.getElementById('agent-grid').innerHTML = AGENTS.map(a => `
    <button class="agent-card ${{a.id === SELECTED ? 'active' : ''}}" onclick="selectAgent('${{a.id}}')">
      <div class="title">${{esc(a.name)}}</div>
      <div class="tag">${{esc(zh ? a.tagZh : a.tagEn)}}</div>
    </button>
  `).join('');

  const agent = AGENTS.find(a => a.id === SELECTED) || AGENTS[0];
  const promptText = zh ? CFG.promptZh : CFG.promptEn;
  let htmlOut = '';

  if (agent.type === 'local' || agent.type === 'hybrid') {{
    const step1Title = zh
      ? `第 1 步：打开电脑终端粘贴运行一键配置（自动配置 ${{agent.name}} + 自动准备桌面工作区）`
      : `Step 1: Run the 1-click setup command (auto-configures ${{agent.name}} + Desktop workspace)`;
    htmlOut += `<div class="step"><h3>${{esc(step1Title)}}</h3>`;
    if (agent.stepsZh) {{
      const list = zh ? agent.stepsZh : agent.stepsEn;
      htmlOut += `<ul style="margin:6px 0 10px 18px;padding:0;font-size:13px;color:#cbd5e1;">` +
        list.map(x => `<li>${{esc(x)}}</li>`).join('') + `</ul>`;
    }}
    htmlOut += `
      <div class="muted">Mac (Terminal):</div>
      <div class="code-box"><code>${{esc(CFG.macCmd)}}</code><button class="btn" onclick="copyText(CFG.macCmd)">${{zh ? '复制 Mac 命令' : 'Copy Mac'}}</button></div>
      <div class="muted" style="margin-top:10px;">Windows (PowerShell):</div>
      <div class="code-box"><code>${{esc(CFG.winCmd)}}</code><button class="btn" onclick="copyText(CFG.winCmd)">${{zh ? '复制 Win 命令' : 'Copy Win'}}</button></div>`;
    if (agent.type === 'hybrid') {{
      htmlOut += `
      <div class="muted" style="margin-top:10px;">${{zh ? '专属 MCP 链接（用于 Connector 界面粘贴）：' : 'Personal MCP URL (for Connector UI):'}}</div>
      <div class="code-box"><code>${{esc(CFG.mcpUrl)}}</code><button class="btn" onclick="copyText(CFG.mcpUrl)">${{zh ? '复制链接' : 'Copy URL'}}</button></div>`;
    }}
    if (agent.warnZh) {{
      htmlOut += `<div class="warn">${{esc(zh ? agent.warnZh : agent.warnEn)}}</div>`;
    }}
    htmlOut += `</div>`;
  }} else {{
    const list = zh ? agent.stepsZh : agent.stepsEn;
    htmlOut += `<div class="step"><h3>${{zh ? ('第 1 步：在 ' + agent.name + ' 添加自定义连接器') : ('Step 1: Add custom connector in ' + agent.name)}}</h3>
      <ul style="margin:6px 0 10px 18px;padding:0;font-size:13px;color:#cbd5e1;">` +
      list.map(x => `<li>${{esc(x)}}</li>`).join('') + `</ul>
      <div class="code-box"><code>${{esc(CFG.mcpUrl)}}</code><button class="btn" onclick="copyText(CFG.mcpUrl)">${{zh ? '复制 MCP 链接' : 'Copy MCP URL'}}</button></div>
    </div>`;
  }}

  htmlOut += `
    <div class="step">
      <h3>${{zh ? '第 2 步：新开一个对话，粘贴发送这句启动语（无需指定文件夹）' : 'Step 2: Open a new chat and send this startup prompt'}}</h3>
      <div class="code-box">
        <code>${{esc(promptText)}}</code>
        <button class="btn" onclick="copyText('${{promptText.replace(/'/g, "\\'")}}')">${{zh ? '复制启动语' : 'Copy Prompt'}}</button>
      </div>
    </div>`;

  document.getElementById('detail-panel').innerHTML = htmlOut;
}}

render();
</script>
</body>
</html>
"""
