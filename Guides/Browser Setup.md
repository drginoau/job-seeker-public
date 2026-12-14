# Browser setup (for the assistant)

Read this yourself. Explain the setup in the chat. Do not send the user to read this guide. Screenshots are shown only in the chat and are never saved as files.

## 1. First test the AI app's built-in browser

Always prefer the browser built into the AI app (never hijack the user's personal default browser). Try in this order:

- The AI app's built-in browser (e.g. Antigravity, Codex, or Cursor built-in browser)
- The AI app's official browser extension (e.g. Claude Code Chrome extension)
- Any other browser tool already provided by the assistant that can open a page and take a screenshot

Open a simple public test page (for example `https://example.com`) and send a screenshot in the chat. If it opens and you can take a screenshot, use this browser for Job Alerts, later application forms, and signing in to LinkedIn / SEEK. If the user needs to sign in, ask them to do it once themselves, then continue after they say they are done.

## 2. Only if that fails, install Playwright MCP as a fallback

Install and configure Playwright MCP only when the existing browser cannot open the test page or cannot take a screenshot. Use a persistent user directory at `Data/Browser Profile` under the product folder (get the absolute path with pathlib, on both Mac and Windows). Pass `--user-data-dir`. Do not also pass `--isolated`. Leave it headed (the default) so the user can sign in. Node.js / `npx` is required.

Replace the path in the config below with that absolute path. Write it yourself. Do not ask the user to open a config file.

### Codex

Write to `~/.codex/config.toml` in the user's home directory (or run the equivalent `codex mcp add`):

```toml
[mcp_servers.playwright]
command = "npx"
args = ["-y", "@playwright/mcp@latest", "--user-data-dir", "/ABS/PATH/Data/Browser Profile"]
```

Or:

```
codex mcp add playwright -- npx -y @playwright/mcp@latest --user-data-dir "/ABS/PATH/Data/Browser Profile"
```

### Claude Code

```
claude mcp add playwright -- npx -y @playwright/mcp@latest --user-data-dir "/ABS/PATH/Data/Browser Profile"
```

Or write this in the project's `.mcp.json`:

```json
{
  "mcpServers": {
    "playwright": {
      "command": "npx",
      "args": ["-y", "@playwright/mcp@latest", "--user-data-dir", "/ABS/PATH/Data/Browser Profile"]
    }
  }
}
```

After setup, open the same test page and send another screenshot in the chat to confirm. Once the user has signed in to LinkedIn / SEEK in this persistent directory, Job Alerts and form filling share that signed-in browser.
