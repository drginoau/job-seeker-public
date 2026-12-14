# Job Seeker Installation, AI Client Setup & Update Guide

This guide covers **Remote MCP Cloud Mode (Recommended, no Python required)**, **Local Full Mode (Python 3)**, and **how to update/refresh MCP after each release**.
Once connected, send one startup sentence in a new chat and your AI assistant will follow a fixed script for setup and daily job runs.

---

## 1. AI Client Compatibility Matrix

> **Capability note**: Job Seeker reads your job-alert inbox, fills forms in a browser, and saves your CV, cover letters, and tracker. Pure cloud-sandbox clients (without local filesystem access) can run all core generation logic, but cannot create local Desktop shortcuts on your computer.

| AI Product / Client | Remote MCP Mode | Local Full Mode (Python) | Local Files & Desktop Shortcuts | Browser Automation | Recommendation |
|---|---|---|---|---|---|
| **Claude Code / Cowork** | Native (`.mcp.json`) | Native | Yes | Yes (Chrome ext / Playwright) | 5/5 Native Recommended |
| **Claude Desktop** | Native (Connectors) | Via local terminal / Cowork | Depends on workspace access | Via local tools / MCP | 4/5 Recommended |
| **ChatGPT Desktop / Codex** | Native (Developer Mode) | Native (Codex) | Yes in local Codex | Codex browser / Playwright | 5/5 Native Recommended |
| **ChatGPT Web** | Supported (Custom Connector) | No | No (cloud sandbox) | Limited (no local login state) | 3/5 Cloud Generation Only |
| **Antigravity IDE / CLI** | Native (MCP config) | Native | Yes | Yes (built-in / Playwright) | 5/5 Native Recommended |
| **Gemini CLI** | Native (`settings.json`) | Native | Yes | Via Playwright MCP | 4/5 Recommended |
| **Gemini Web** | No local workspace | No | No | No | 2/5 Use Antigravity or CLI |
| **xAI Grok CLI / Grok Build** | Native (`grok mcp add`) | Native | Yes | Via Playwright MCP | 4/5 Recommended |
| **xAI Grok Bot (Desktop / Cloud)** | Supported (Custom Connector) | Depends on local terminal | Desktop: Yes / Cloud: No | Depends on environment | 3/5 Supported via MCP |
| **Meta AI Muse** | Native (Custom Connector) | No (Secure Cloud VM) | No Desktop shortcuts (download from VM) | Yes (cloud browser) | 3/5 Cloud Agent Supported |
| **Cursor** | Native (`.mcp.json`) | Native | Yes | Yes (built-in / Playwright) | 5/5 Native Recommended |

---

## 2. Mode A: Remote MCP Cloud Mode (Recommended, Zero Python Setup)

If you received a personal onboarding link or customer zip (including `.mcp.json`, `.cursor/mcp.json`, `.gemini/settings.json`, and 1-click setup scripts), **you do not need Python or `pip install`**.

> **Fastest 1-Click Setup (Recommended)**:
> - Personal 1-click setup page: `https://job-seeker.example.com/start?api_key=YOUR_API_KEY` (or double-click `Start Here.html`, `Setup Mac.command`, or `Setup Windows.bat` inside the folder).
> - Direct latest package download: `https://job-seeker.example.com/download/client.zip?api_key=YOUR_API_KEY`
> - The setup script auto-detects Antigravity, Claude Code, Claude Desktop, Cursor, Codex, Gemini CLI, and Grok CLI on your machine, writes `job-seeker` config, cleans stale caches, tests connectivity, and copies the startup prompt to your clipboard.

Your personal Remote MCP URL:

```text
https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY
```

*(Note: If you received a packaged zip or email from the administrator, the URLs above have already been updated with your personal key. If they still show the placeholder, copy the full `"url"` value from `.mcp.json` in this folder.)*

---

## 3. How to Update After Receiving a Release Notice

Most Job Seeker improvements happen on the **cloud MCP server**, so you do not need to reinstall anything. However, AI clients cache MCP tool schemas and prompts:

1. **Standard server update (cloud scripts, rules, or templates updated)**:
   - Follow the **Update / Refresh MCP** steps for your AI client below, then **open a new chat** (existing chats keep old cached instructions).
2. **Client file update (when the release notice asks you to sync `AGENTS.md` or local configs)**:
   - Download the latest zip from `https://job-seeker.example.com/download/client.zip?api_key=YOUR_API_KEY` (or via `/start?api_key=YOUR_API_KEY`).
   - Overwrite only `AGENTS.md`, `CLAUDE.md`, `Installation and Update CN.md`, and `Installation and Update EN.md` — **never overwrite `Profile/`, `Data/`, or `Config/Config.yaml`**.
   - Refresh/restart MCP as shown below and start a new chat.

---

## 4. Per-Platform Setup & Update Steps

### 1. Claude Code / Cursor

1. **Install & Connect**:
   1. Unzip the package and open the `Job Seeker` folder directly in Claude Code or Cursor.
   2. When prompted to enable `.mcp.json`, click **Allow / Enable** (or run: `claude mcp add --transport http job-seeker "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"`).
   3. Confirm the `job-seeker` tools (`whoami`, `get_prompt`, `run_script`, etc.) appear.
2. **Update / Refresh MCP**:
   - **Claude Code**: Run `/mcp` in chat, select `job-seeker` -> **Reconnect** (or restart Claude Code), then **start a new chat**.
   - **Cursor**: Open **Cursor Settings -> Features -> MCP**, click Refresh (or toggle `job-seeker` off and back on), then **start a new chat**.
   - If the update notice mentions client files, replace `AGENTS.md` / `CLAUDE.md` from the latest zip.

### 2. Claude Desktop

1. **Install & Connect**:
   1. Open Claude Desktop -> **Settings** -> **Connectors**.
   2. Click **Add custom connector** and name it `job-seeker`.
   3. Paste your personal Remote MCP URL, save, and enable it.
   4. Ask Claude to check the Job Seeker connection; it should call `whoami()` and return your license status. *(For local folder writes and Desktop shortcuts, use Claude Code or grant local workspace access via Cowork.)*
2. **Update / Refresh MCP**:
   1. Open **Settings -> Connectors**, toggle `job-seeker` off and back on (or click Refresh/Reconnect, or quit and reopen Claude Desktop).
   2. **Start a new chat** before running any workflow.

### 3. ChatGPT Desktop / Codex

1. **Install & Connect**:
   - **ChatGPT Desktop / Codex UI**:
     1. Open **Settings** -> **Features / Security** and turn on **Developer mode**.
     2. Go to **Connectors / MCP Servers** (or **Plugins**) and click **+ Add Custom Connector**.
     3. Set Name to `job-seeker`, paste your personal Remote MCP URL, keep auth as-is (your `api_key` is already in the URL), and click **Create / Connect**.
   - **Codex CLI config** (edit `~/.codex/config.toml`):
     ```toml
     [mcp_servers.job_seeker]
     url = "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
     ```
   - **Note**: Prefer opening the `Job Seeker` folder in a local **Codex** workspace. ChatGPT Web runs in a cloud sandbox and cannot create local Desktop shortcuts.
2. **Update / Refresh MCP**:
   1. **Codex / ChatGPT Desktop**: Open **Settings -> Connectors / MCP Servers**, click **Refresh / Reconnect** on `job-seeker` (or quit and reopen the app), then **start a new chat**.
   2. **Codex CLI**: Exit the current session and relaunch `codex`.
   3. If the update notice mentions workspace entry rules, download the latest zip from your direct link and replace only `AGENTS.md` (keep `Config/`, `Profile/`, and `Data/`).

### 4. Google Antigravity / Gemini CLI

1. **Install & Connect**:
   - **Antigravity App / IDE** (always use `job-seeker` with no spaces as the server name):
     1. Unzip and open the `Job Seeker` folder in Antigravity.
     2. Open **Customizations -> Installed -> MCP Servers** (or in IDE: **`...` > MCP Servers > Manage MCP Servers > View raw config**), and add to `~/.gemini/config/mcp_config.json` (or ask the assistant to write it for you):
        ```json
        {
          "mcpServers": {
            "job-seeker": {
              "url": "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
            }
          }
        }
        ```
     3. **Important**: After saving, click **⋮ -> Restart** next to `job-seeker` under **MCP Servers** (or restart Antigravity), then **start a new chat** (opening a new chat alone does not reload `mcp_config.json`).
     4. Or add via Antigravity CLI:
        ```bash
        agy mcp add --scope user job-seeker "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
        ```
   - **Gemini CLI**: Edit `~/.gemini/settings.json` and add under `mcpServers`:
     ```json
     {
       "mcpServers": {
         "job-seeker": {
           "httpUrl": "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
         }
       }
     }
     ```
2. **Update / Refresh MCP**:
   - **Antigravity**: Go to **Customizations -> Installed -> MCP Servers**, click **⋮ -> Restart** on `job-seeker` (or restart Antigravity), then **start a new chat**.
   - **Gemini CLI**: Run `/mcp refresh` in session (or exit and relaunch `gemini`).
   - If the update notice mentions `AGENTS.md`, copy only `AGENTS.md` from the latest zip into your workspace.

### 5. xAI Grok (Grok CLI / Grok Bot)

1. **Install & Connect**:
   - **Grok CLI / Grok Build (recommended for local access)**:
     1. Run in your terminal:
        ```bash
        grok mcp add job-seeker -t http -u "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
        ```
     2. Verify with `grok mcp list` and `grok mcp test job-seeker`.
   - **Grok Bot (Desktop App / Cloud Agent)**:
     1. Open **Connect apps** -> **Add a custom connector**, enter `job-seeker` and your personal Remote MCP URL (or instruct Grok Bot in chat to add the custom MCP server URL).
2. **Update / Refresh MCP**:
   - **Grok CLI**: Run `grok mcp test job-seeker` and open a fresh session.
   - **Grok Bot**: Open **Connect apps**, refresh/reconnect `job-seeker` (or toggle off/on), then **start a new chat**.

### 6. Meta AI Muse

1. **Install & Connect**:
   1. Open Muse -> **Settings** -> **Connectors** -> **Add Custom Connector**.
   2. Name it `job-seeker`, paste your personal Remote MCP URL, and save (or ask Muse in chat to connect the custom MCP URL).
   3. Start a new chat and confirm the connector is enabled.
   *(Note: Meta AI Muse runs inside Meta's Secure Cloud VM and cannot create local Desktop shortcuts; download generated files directly from the workspace.)*
2. **Update / Refresh MCP**:
   1. Open **Settings -> Connectors**, refresh or toggle `job-seeker` off and back on.
   2. **Start a new chat** to pick up the latest server rules.

---

## 5. Mode B: Local Full Mode (Self-Hosted Python Repo)

If you have the full repository (including `Skills/`, `Lib/`, and `Requirements.txt`), you can run everything locally without Remote MCP:

1. **Install Python 3**:
   - **Mac**: Install from python.org or `brew install python`; verify with `python3 --version`.
   - **Windows**: Install from python.org (**check "Add Python to PATH"**); verify with `py --version`.
2. **Install dependencies**: Run in the project root folder:
   ```bash
   python -m pip install -r Requirements.txt
   ```
   *(On Windows, use `py -m pip install -r Requirements.txt` if `python` is not recognized.)*
3. **Open the folder** in Claude Code, Codex, Antigravity, Cursor, Gemini CLI, or Grok CLI and send the startup prompt below.
4. **Safe upgrades (Update)**: When upgrading later, overwrite only product files (`Skills/`, `Lib/`, `Guides/`, `Templates/`, `README.md`) and re-run `python -m pip install -r Requirements.txt`. **Never overwrite `Profile/`, `Data/`, or `Config/Config.yaml`**.

---

## 6. First-Turn Startup Prompt

Once connected or updated, start a **new chat** and send (works both in a local workspace and in pure cloud chats):

```text
Please call whoami and get_prompt(target="readme") on the job-seeker MCP server, then initialize job seeker following the instructions.
```

After setup is complete, start any daily run with:

```text
Start today's job search
```

---

## 7. Troubleshooting & FAQ

1. **The assistant cannot see `job-seeker` tools, or still gets `Unauthorized` / old behaviour after an update.**
   - Make sure the server name is `job-seeker` (no spaces). After editing config or receiving a server update, always **Restart / Refresh** `job-seeker` in your client's MCP/Connectors panel and **start a new chat**.
2. **Can I paste or upload my resume and drafts directly in chat?**
   - **Yes.** Upload your `.docx` (preferred), `.pdf`, or paste text directly in chat and the AI will save them into `Profile/` for you.
3. **Why can't cloud-sandbox clients create Desktop shortcuts?**
   - Cloud sandboxes (ChatGPT Web, Meta AI Muse) cannot touch your local filesystem. Use Claude Code, local Codex, Antigravity, or Cursor for Desktop shortcuts and local scheduling.
4. **API key invalid or expired?**
   - Reply to your onboarding/update email, or contact the administrator, to renew your key or request a fresh link.
