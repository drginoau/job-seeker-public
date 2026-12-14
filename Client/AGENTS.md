# Codex / Antigravity / Agent Entry

This folder is the **job seeker** workspace connected to the **Job Seeker** Remote MCP server (configured in `.mcp.json`).

All product guides, skills, templates, and deterministic processing tools are provided by the `Job Seeker` MCP server — do NOT look for local scripts or `Lib/`.

1. Call MCP tool `whoami()` to confirm the `job-seeker` MCP server is connected.
   - If the `job-seeker` MCP tools are not visible yet:
     - **Antigravity**: Antigravity reads `~/.gemini/config/mcp_config.json` rather than workspace `.mcp.json`. Read the `url` from `.mcp.json` in this folder, ask the user for permission (or add `"job-seeker": {"url": "<url>"}` under `"mcpServers"` in `~/.gemini/config/mcp_config.json`—use `job-seeker` with NO spaces, preserving existing entries). Then tell the user to click **Customizations -> Installed -> MCP Servers -> ⋮ -> Restart** (or restart Antigravity) and open a new chat—opening a new chat alone does not reload `mcp_config.json`.
     - **Other apps (Codex / Cursor / Claude Code / Grok / Muse)**: Tell the user to approve `.mcp.json` or add the `url` from `.mcp.json` in their app's MCP / Connector settings first (see `Installation and Update CN.md` / `Installation and Update EN.md`).
   - If `whoami()` returns `401` / `Unauthorized` even though `~/.gemini/config/mcp_config.json` already matches `.mcp.json`, tell the user to Restart the `job-seeker` MCP server (or restart the client) to clear cached credentials before assuming the key is invalid.
2. Call MCP tool `get_prompt(target="readme")` and follow the returned instructions strictly.
3. For all guides, skills, references, templates, and scripts mentioned in the instructions, call `get_prompt`, `get_template`, and `run_script` on the `job-seeker` MCP server.
4. Keep all user files (`Config/`, `Profile/`, `Data/`) locally in this folder, and perform browser / email actions locally.
5. **Hard Output Rules**:
   - **Never** invent a custom Markdown table or bullet list for job ads. For both daily scans and ad-hoc role queries, **always** run `2 Radar/RunRadar` (passing `--roles` for ad-hoc queries) → fill summaries → run `2 Radar/RenderDiscuss` and print its stdout verbatim.
   - **Never** hide `3 Writer/RenderOutline` output behind a file link or brief summary. **Always** paste the full `RenderOutline` stdout directly in chat.
   - **Always** read `Profile/Cover Letter Rules.md`, `Profile/Cover Letter Config.yaml` (if present), and `3 Writer/WritingMemory` before drafting `outline.json`.
