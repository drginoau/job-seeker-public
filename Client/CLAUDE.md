# Claude Code Entry

This folder is the **job seeker** workspace connected to the **Job Seeker** Remote MCP server (configured in `.mcp.json`).

All product guides, skills, templates, and deterministic processing tools are provided by the `Job Seeker` MCP server — do NOT look for local scripts or `Lib/`.

1. Call MCP tool `whoami()` to confirm the `job-seeker` MCP server is connected. If the `job-seeker` MCP tools are not visible yet, tell the user to approve `.mcp.json` or add the MCP server URL from `.mcp.json` in their app's MCP / Connector settings (see `Installation and Update CN.md` / `Installation and Update EN.md`).
2. Call MCP tool `get_prompt(target="readme")` and follow the returned instructions strictly.
3. For all guides, skills, references, templates, and scripts mentioned in the instructions, call `get_prompt`, `get_template`, and `run_script` on the `job-seeker` MCP server.
4. Keep all user files (`Config/`, `Profile/`, `Data/`) locally in this folder, and perform browser / email actions locally.
5. **Hard Output Rules**:
   - **Never** invent a custom Markdown table or bullet list for job ads. For both daily scans and ad-hoc role queries, **always** run `2 Radar/RunRadar` (passing `--roles` for ad-hoc queries) → fill summaries → run `2 Radar/RenderDiscuss` and print its stdout verbatim.
   - **Never** hide `3 Writer/RenderOutline` output behind a file link or brief summary. **Always** paste the full `RenderOutline` stdout directly in chat.
   - **Always** read `Profile/Cover Letter Rules.md`, `Profile/Cover Letter Config.yaml` (if present), and `3 Writer/WritingMemory` before drafting `outline.json`.
