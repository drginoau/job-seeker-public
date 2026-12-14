# job seeker (Remote MCP Client)

无需安装 Python，无需 `pip install`，不受终端断网沙箱限制。  
No Python installation or `pip install` required, and unaffected by offline terminal sandboxes.

详细接入指南（含 **Claude Code / Claude Desktop / ChatGPT & Codex / Antigravity / Gemini CLI / xAI Grok / Meta AI Muse / Cursor**）请看：  
For full setup instructions (covering **Claude, ChatGPT/Codex, Antigravity/Gemini, xAI Grok, Meta AI Muse, Cursor**), see:
- 中文：[Installation and Update CN.md](Installation%20and%20Update%20CN.md)
- English: [Installation and Update EN.md](Installation%20and%20Update%20EN.md)

## 快速开始 / Quick Start

- **最快方式（全部本地桌面 / CLI 工具通用）**：
  双击文件夹里的 **`Start Here.html`**（或 Mac 双击 **`Setup Mac.command`** / Windows 双击 **`Setup Windows.bat`**），3 秒自动配好 Antigravity、Claude Code、Claude Desktop、Cursor、Codex、Gemini CLI、Grok CLI 并复制启动语。  
  **Fastest (All local/CLI apps)**: Open **`Start Here.html`** (or double-click **`Setup Mac.command`** on Mac / **`Setup Windows.bat`** on Windows) to auto-configure Antigravity, Claude, Cursor, Codex, Gemini CLI, and Grok CLI in seconds.

- **Claude Code / Cursor / Gemini CLI（解压即用）**：
  1. 解压后直接用软件打开 `Job Seeker` 文件夹（已内置 `.mcp.json`、`.cursor/mcp.json`、`.gemini/settings.json`）。  
     Unzip and open the `Job Seeker` folder directly (`.mcp.json`, `.cursor/mcp.json`, and `.gemini/settings.json` are pre-bundled).
  2. 发送：`请调用 job-seeker MCP 的 whoami 和 get_prompt(target="readme")，然后按指引帮我初始化 job seeker。`  
     Send: `Please call whoami and get_prompt(target="readme") on the job-seeker MCP server, then initialize job seeker following the instructions.`

- **Antigravity**：
  1. 解压并用 Antigravity 打开 `Job Seeker` 文件夹。  
     Unzip and open the `Job Seeker` folder in Antigravity.
  2. 添加远程 MCP（任选其一，只需做一次，服务器名请用无空格的 `job-seeker`）：  
     Add the remote MCP server once (use `job-seeker` with no spaces):
     - 在 **Customizations → Installed → MCP Servers**（或 IDE 右上角 **`...` > MCP Servers > Manage MCP Servers > View raw config**）中新增 `"job-seeker"`，URL 复制 `.mcp.json` 里的 `url`；或先发送启动语让助手自动写入 `~/.gemini/config/mcp_config.json`。  
       In **Customizations → Installed → MCP Servers** (or IDE **`...` > MCP Servers > Manage MCP Servers > View raw config**), add `"job-seeker"` with the `url` from `.mcp.json`; or send the prompt below so the assistant writes `~/.gemini/config/mcp_config.json` for you.
     - **重要**：修改配置后，务必在 **MCP Servers** 里点 **⋮ → Restart（重启）**，或彻底重启 Antigravity，再**新开一个对话**（仅新开对话不会重载配置）。  
       **Important**: After editing the config, click **⋮ → Restart** under **MCP Servers** (or restart Antigravity), then **start a new chat** (a new chat alone does not reload `mcp_config.json`).
  3. 发送：`请调用 job-seeker MCP 的 whoami 和 get_prompt(target="readme")，然后按指引帮我初始化 job seeker。`  
     Send: `Please call whoami and get_prompt(target="readme") on the job-seeker MCP server, then initialize job seeker following the instructions.`

- **ChatGPT Desktop / Codex / Grok / Meta AI Muse / Claude Desktop**：
  1. 在软件的 **Connectors / MCP 设置**里新增远程 MCP 服务器，名称填 `job-seeker`（无空格），URL 复制当前文件夹 `.mcp.json` 中的 `url`（已内置你的专属激活码）。详细步骤见 `Installation and Update CN.md` / `Installation and Update EN.md`。  
     In your app's **Connectors / MCP settings**, add a remote MCP server named `job-seeker` (no spaces) and paste the `url` from `.mcp.json` (your personal API key is already included). See `Installation and Update CN.md` / `Installation and Update EN.md` for step-by-step instructions.
  2. 打开 `Job Seeker` 文件夹（或新建对话），发送：`请调用 job-seeker MCP 的 whoami 和 get_prompt(target="readme")，然后按指引帮我初始化 job seeker。`  
     Open the `Job Seeker` folder (or start a new chat) and send: `Please call whoami and get_prompt(target="readme") on the job-seeker MCP server, then initialize job seeker following the instructions.`

你的简历、求职进度表和记忆库全部保存在你本机（或当前会话工作区），云端 MCP 服务器不留存任何个人数据。  
Your resume, tracker, and memory stay in your local workspace; the cloud MCP server does not retain personal data.
