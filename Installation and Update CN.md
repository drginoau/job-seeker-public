# Job Seeker 安装、接入与更新指南（Installation & Update）

本指南覆盖 **云端 Remote MCP 模式（推荐，免装 Python）**、**本地完整模式（Python 3）**，以及**每次服务端或客户端更新后的刷新方法**。  
无论你使用哪款 AI 工具，接入后只需在对话里发送一句启动语，AI 就会按固定剧本引导完成初始化与每日求职流程。

---

## 一、主流 AI 客户端兼容性矩阵

> **能力说明**：Job Seeker 需要读取你的求职邮箱、使用浏览器填表、并把简历/进度表保存到文件夹。纯云端对话沙箱（无本机磁盘权限）可以运行全部核心生成逻辑，但无法直接在你电脑桌面创建快捷方式。

| AI 产品 / 入口 | Remote MCP 云端模式 | 本地完整模式 (Python) | 本机文件 & 桌面快捷方式 | 内置/可控浏览器 | 推荐等级 |
|---|---|---|---|---|---|
| **Claude Code / Cowork** | 原生支持（`.mcp.json`） | 原生支持 | 支持 | 支持（Chrome 扩展 / Playwright） | ★★★★★ 原生推荐 |
| **Claude Desktop** | 原生支持（Connectors） | 需配合本机终端/Cowork | 视工作区权限 | 需配合本机工具/MCP | ★★★★☆ 推荐 |
| **ChatGPT Desktop / Codex** | 原生支持（Developer Mode） | 原生支持（Codex） | Codex 本机模式支持 | Codex 内置浏览器 / Playwright | ★★★★★ 原生推荐 |
| **ChatGPT 网页版** | 支持（Custom Connector） | 不支持 | 不支持（云端沙箱） | 有限（不支持本机登录态） | ★★★☆☆ 仅云端生成 |
| **Antigravity IDE / CLI** | 原生支持（MCP 配置） | 原生支持 | 支持 | 支持（内置浏览器 / Playwright） | ★★★★★ 原生推荐 |
| **Gemini CLI** | 原生支持（`settings.json`） | 原生支持 | 支持 | 需 Playwright MCP | ★★★★☆ 推荐 |
| **Gemini 网页版** | 不直接支持本机工作区 | 不支持 | 不支持 | 不支持 | ★★☆☆☆ 需改用 Antigravity/CLI |
| **xAI Grok CLI / Grok Build** | 原生支持（`grok mcp add`） | 原生支持 | 支持 | 需 Playwright MCP | ★★★★☆ 推荐 |
| **xAI Grok Bot（桌面/云端代理）** | 支持（Custom Connector） | 视本地终端权限 | 桌面版支持 / 云端版不支持 | 视本地环境 | ★★★☆☆ 支持 MCP |
| **Meta AI Muse** | 原生支持（Custom Connector） | 不支持（安全云端 VM） | 不支持本机桌面快捷方式（结果存云端 VM 下载） | 支持（云端浏览器） | ★★★☆☆ 云端代理可用 |
| **Cursor** | 原生支持（`.mcp.json`） | 原生支持 | 支持 | 支持（内置/Playwright） | ★★★★★ 原生推荐 |

---

## 二、模式 A：Remote MCP 云端模式（推荐，零配置 Python）

如果你收到的是客户专属链接或压缩包（内含 `.mcp.json`、`.cursor/mcp.json`、`.gemini/settings.json` 与一键脚本），**无需安装 Python，无需 `pip install`**。

> **最快 1 步接入（推荐）**：
> - 打开专属引导页：`https://job-seeker.example.com/start?api_key=YOUR_API_KEY`（或直接双击文件夹里的 `Start Here.html` / `Setup Mac.command` / `Setup Windows.bat`）。
> - 专属最新版压缩包直链：`https://job-seeker.example.com/download/client.zip?api_key=YOUR_API_KEY`
> - 脚本会自动检测本机已安装的 Antigravity、Claude Code、Claude Desktop、Cursor、Codex、Gemini CLI、Grok CLI 并完成全部配置、清理旧缓存、测试连通性，并把首句启动语复制到剪贴板。

你的专属 Remote MCP 地址：

```text
https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY
```

*(注：若你是通过管理员发卡或邮件获得本文件，上方的链接已被自动替换为你的专属激活码；若仍显示占位符，请从本文件夹 `.mcp.json` 的 `"url"` 字段复制完整链接。)*

---

## 三、收到更新通知后如何 Update（先看这里）

Job Seeker 绝大多数功能更新都在**云端 MCP 服务端**完成，不需要重新配环境，但客户端通常会缓存 MCP 工具列表或本地入口文件：

1. **常规服务端更新（只改了云端脚本、规则或模板）**：
   - 在你使用的 AI 客户端里按下方对应平台的「**更新 / 刷新 MCP**」步骤刷新连接，然后**新开一个对话**即可生效（旧对话会继续沿用旧缓存）。
2. **客户端文件更新（通知里提示同步 `AGENTS.md` / 配置时）**：
   - 点你的专属直链 `https://job-seeker.example.com/download/client.zip?api_key=YOUR_API_KEY`（或打开 `/start?api_key=YOUR_API_KEY`）下载最新压缩包；
   - 只覆盖 `AGENTS.md`、`CLAUDE.md`、`Installation and Update CN.md`、`Installation and Update EN.md` 等入口文件，**切勿覆盖你的 `Profile/`、`Data/` 和 `Config/Config.yaml`**；
   - 随后同样按下方步骤刷新 MCP 并新开对话。

---

## 四、各平台安装与更新步骤（Installation & Update）

### 1. Claude Code / Cursor

1. **安装接入**：
   1. 解压压缩包，用 Claude Code 或 Cursor 直接打开 `Job Seeker` 文件夹。
   2. 弹窗提示启用项目里的 `.mcp.json` 时，点击 **允许 / Enable**（或在终端执行：`claude mcp add --transport http job-seeker "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"`）。
   3. 确认工具列表里已出现 `job-seeker`（含 `whoami`、`get_prompt`、`run_script` 等）。
2. **更新 / 刷新 MCP（Update）**：
   - **Claude Code**：在当前会话输入 `/mcp` → 找到 `job-seeker` 选择 **Reconnect（重新连接）**，或退出后重开终端并**新开对话**。
   - **Cursor**：打开 **Cursor Settings → Features → MCP**（或工具面板）→ 点击 `job-seeker` 旁的刷新按钮（或先关闭再开启开关），然后**新开对话**。
   - 若更新通知提示同步本地文件，按第三节覆盖 `AGENTS.md` / `CLAUDE.md`。

### 2. Claude Desktop

1. **安装接入**：
   1. 打开 Claude Desktop → **Settings（设置）** → **Connectors（连接器）**。
   2. 点击 **Add custom connector（添加自定义连接器）**，名称填 `job-seeker`。
   3. URL 粘贴你的专属 Remote MCP 地址，保存并启用。
   4. 在对话里输入“检查 Job Seeker 连接”，AI 应能调用 `whoami()` 返回授权状态。*(若需读写本地文件夹和桌面快捷方式，建议在 Claude Desktop 中开启本地工作区权限或使用 Claude Code。)*
2. **更新 / 刷新 MCP（Update）**：
   1. 打开 **Settings → Connectors** → 找到 `job-seeker`，先关闭再重新开启（或点击刷新/重连，也可彻底退出并重开 Claude Desktop）。
   2. 务必**新开一个对话**后再执行任务。

### 3. ChatGPT Desktop / Codex

1. **安装接入**：
   - **图形界面（ChatGPT Desktop / Codex）**：
     1. 打开 **Settings（设置）** → **Features / Security**，打开 **Developer mode（开发者模式）**。
     2. 进入 **Connectors / MCP Servers（或 Plugins）**，点击 **+ Add Custom Connector**。
     3. 名称填 `job-seeker`，URL 粘贴你的专属 Remote MCP 地址，认证方式选无额外 OAuth（已包含 `api_key` 参数），点击 **Create / Connect**。
   - **Codex CLI 配置文件方式**（编辑 `~/.codex/config.toml`）：
     ```toml
     [mcp_servers.job_seeker]
     url = "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
     ```
   - **提示**：请优先在 **Codex 本地工作区**打开 `Job Seeker` 文件夹运行；纯网页版 ChatGPT 无法直接在电脑桌面创建快捷方式。
2. **更新 / 刷新 MCP（Update）**：
   1. **Codex / ChatGPT Desktop**：打开 **Settings → Connectors / MCP Servers**，对 `job-seeker` 点击 **Refresh / Reconnect**（或完全退出再重开客户端），然后**新开一个对话**。
   2. **Codex CLI**：退出当前会话重新运行 `codex`。
   3. 若更新通知提示更新了工作区入口规范，请重新下载专属直链里的最新包，只覆盖本地 `AGENTS.md`（保留 `Config/`、`Profile/`、`Data/`）。

### 4. Google Antigravity / Gemini CLI

1. **安装接入**：
   - **Antigravity App / IDE**（服务器名称请使用无空格的 `job-seeker`）：
     1. 解压并用 Antigravity 打开 `Job Seeker` 文件夹。
     2. 在左侧 **Customizations → Installed → MCP Servers**（或 IDE Agent 面板右上角 **`...` > MCP Servers > Manage MCP Servers > View raw config**）打开配置，在 `~/.gemini/config/mcp_config.json` 中加入（或让助手帮你写入）：
        ```json
        {
          "mcpServers": {
            "job-seeker": {
              "url": "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
            }
          }
        }
        ```
     3. **重要**：保存后，务必在 **MCP Servers** 里点击 `job-seeker` 右侧 **⋮ → Restart（重启）**，或彻底重启 Antigravity，然后再**新开一个对话**（仅新开对话不会重载 `mcp_config.json`）。
     4. Antigravity CLI 也可一键添加：
        ```bash
        agy mcp add --scope user job-seeker "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
        ```
   - **Gemini CLI**：编辑 `~/.gemini/settings.json`，在 `mcpServers` 中加入：
     ```json
     {
       "mcpServers": {
         "job-seeker": {
           "httpUrl": "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
         }
       }
     }
     ```
2. **更新 / 刷新 MCP（Update）**：
   - **Antigravity**：进入 **Customizations → Installed → MCP Servers**，点击 `job-seeker` 右侧 **⋮ → Restart**（或完全重启 Antigravity），然后**新开一个对话**。
   - **Gemini CLI**：在会话内输入 `/mcp refresh`（若客户端版本不支持该命令，直接退出并重新启动 `gemini`）。
   - 若更新通知提示更新了 `AGENTS.md`，用最新包只覆盖工作区里的 `AGENTS.md`。

### 5. xAI Grok（Grok CLI / Grok Bot）

1. **安装接入**：
   - **Grok CLI / Grok Build（推荐本机方式）**：
     1. 在终端运行：
        ```bash
        grok mcp add job-seeker -t http -u "https://job-seeker.example.com/mcp?api_key=YOUR_API_KEY"
        ```
     2. 运行 `grok mcp list` 与 `grok mcp test job-seeker` 确认连通。
   - **Grok Bot（桌面版 / 云端代理）**：
     1. 打开 **Connect apps** → **Add a custom connector**，填入名称 `job-seeker` 与你的专属 Remote MCP 地址（也可直接在对话指令中让 Bot 添加该自定义 MCP 地址）。
2. **更新 / 刷新 MCP（Update）**：
   - **Grok CLI**：运行 `grok mcp test job-seeker` 刷新连通状态，并新开会话。
   - **Grok Bot**：进入 **Connect apps**，刷新/重连 `job-seeker` 连接器（或关闭再重开），然后**新开一个对话**。

### 6. Meta AI Muse

1. **安装接入**：
   1. 打开 Muse → **Settings（设置）** → **Connectors（连接器）** → **Add Custom Connector**。
   2. 名称填 `job-seeker`，粘贴你的专属 Remote MCP 地址并保存（也可在对话中让 Muse 接入该自定义 MCP URL）。
   3. 新建对话，确认工具已启用。
   *(注：Muse 运行在云端安全虚拟机中，无法直接在电脑桌面建快捷方式，结果文件可在会话/工作区下载。)*
2. **更新 / 刷新 MCP（Update）**：
   1. 打开 **Settings → Connectors**，对 `job-seeker` 执行刷新或先关闭再开启。
   2. **新开一个对话**即可使用最新服务端规则。

---

## 五、模式 B：本地完整模式（开发者 / 自托管 Python 版）

如果你拿到的是完整源码仓库（包含 `Skills/`、`Lib/`、`Requirements.txt`），不经过 Remote MCP 即可全本机运行：

1. **安装 Python 3**：
   - **Mac**：从 python.org 下载安装包，或执行 `brew install python`，用 `python3 --version` 确认。
   - **Windows**：从 python.org 下载安装包（**务必勾选 Add Python to PATH**），用 `py --version` 确认。
2. **安装依赖**：在项目根目录终端执行：
   ```bash
   python -m pip install -r Requirements.txt
   ```
   *(Windows 若提示找不到 `python`，改用 `py -m pip install -r Requirements.txt`。)*
3. **打开项目**：用 Claude Code、Codex、Antigravity、Cursor、Gemini CLI 或 Grok CLI 打开 `Job Seeker` 根目录，发送下方启动指令即可。
4. **本地版升级（Update 不丢数据）**：日后升级版本时，只覆盖 `Skills/`、`Lib/`、`Guides/`、`Templates/`、`README.md` 等程序文件，并重新跑一次 `python -m pip install -r Requirements.txt`，**切勿覆盖 `Profile/`、`Data/` 和 `Config/Config.yaml`**。

---

## 六、首句启动指令

接入或更新完成后，在**新对话**里发送下面任意一句即可：

- 中文启动：
  ```text
  请调用 job-seeker MCP 的 whoami 和 get_prompt(target="readme")，然后按指引帮我初始化 job seeker。
  ```
- English startup:
  ```text
  Please call whoami and get_prompt(target="readme") on the job-seeker MCP server, then initialize job seeker following the instructions.
  ```

初始化完成后，日常启动只需发送：
- `开始今日求职流程` / `Start today's job search`

---

## 七、常见问题（FAQ）

1. **AI 说看不到 `job-seeker` 工具，或修改/更新配置后仍报 `Unauthorized` / 走旧规则怎么办？**
   - 确认配置里的服务器名用的是无空格的 `job-seeker`；修改或更新后，务必按第四节对应客户端执行 **Restart / Refresh MCP**（或重启客户端）并**新开一个对话**。
2. **可以把简历和草稿直接发在聊天框里吗？**
   - **可以。** 你可以直接把简历（优先 `.docx` 原件，或 PDF / 文本）、Cover Letter 草稿、申请邮件草稿、外联草稿粘贴/上传进对话，AI 会自动帮你保存到 `Profile/` 对应位置。
3. **云端沙箱版（ChatGPT 网页 / Meta Muse）能建桌面快捷方式吗？**
   - 不能。纯云端沙箱无法操作你的个人电脑文件系统；此时 AI 会跳过桌面快捷方式，直接提供文件下载说明。需要桌面快捷方式和本机自动定时运行，请使用 Claude Code、Codex 本地版、Antigravity 或 Cursor。
4. **提示 API Key 无效或过期怎么办？**
   - 请直接回复部署/更新邮件，或联系管理员，续期或重新获取激活链接。
