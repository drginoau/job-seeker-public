# Data/

Runtime files for this user's search. Do not overwrite this folder when upgrading the product.

- `Tracker.xlsx`: English progress sheet (copied from `Templates/Tracker.xlsx` at init)
- `Pending.md`: items waiting for the user (`Skills/1 Manager/Scripts/Pending.py`); copied at init from `Templates/Pending CN.md` or `Templates/Pending EN.md`
- `memory/qa.md`: saved form answers (`Skills/4 Apply/Scripts/AnswerLookup.py`); English only, copied at init from `Templates/QA.md`
- `memory/preferences.md`: lasting preferences the user has stated; English only, copied at init from `Templates/Preferences.md`
- `Scan Cursor.json`: end of the last radar email window, so windows join end to end
- `jobs/raw/<YYYY-MM-DD>/`: raw Job Alert emails (`.eml` / `.html` / `.txt`) saved by the assistant
- `cover letter/<No> <Short Company>/`: cover letter and application documents for one job
- `outreach/<No> <Short Company>/`: outreach drafts for one job
- `logs/`: radar run logs (`Radar YYYY-MM-DD.json` and `.md`)
- `backups/`: tracker snapshots
- `Browser Profile/`: persistent browser login data if Playwright MCP is used as a fallback; local only, not part of the product zip
