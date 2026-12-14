---
name: 2 Radar
description: Parses Job Alert emails, dedupes and classifies jobs, and verifies counts.
---

# 2 Radar

## Hard Output Rule (Never Violate)

**Never** output a custom Markdown table, bullet list, or ad-hoc summary for job ads. Whether this is a scheduled daily scan **or** an ad-hoc user query for a specific role (e.g. "find Junior Estimator ads from yesterday's emails"), you **must** save the raw emails, run `RunRadar.py` (passing `--roles` when the user asks for a specific role), fill `company_summary` and `role_summary`, run `RenderDiscuss.py`, and print `RenderDiscuss.py` stdout **verbatim**.

Find jobs from Job Alert emails and post-application recommended-job emails. Do not search platform websites. Alerts themselves are created in init step 6. Talk to the user in `Config.yaml` `language` (`zh` or `en`), following `Guides/Workflow Script CN.md` / `Guides/Workflow Script EN.md`. Logs and the discuss list use that language.

## What the assistant does

1. Compute the exact scan window in code (never do date math by hand):

   `python "Skills/2 Radar/Scripts/GetWindow.py"`

   This joins seamlessly from `Data/Scan Cursor.json` (`last_end`) to yesterday 23:59 local time, so daily, multi-day, weekly, or ad-hoc runs never miss emails. On the very first run you may pass `--lookback-days N` if the user wants more than 1 day.
2. In `connected_email`, read every mail in that window from the configured platforms' sender domains (SEEK, LinkedIn, Indeed — including recommended-job mail after an application).
3. Save each raw message as `.eml` (preferred) or `.html` / `.txt` into `Data/Jobs/Raw/<YYYY-MM-DD>/`. Do not skip files; completeness matters more than speed.
4. Run the pipeline:

   `python "Skills/2 Radar/Scripts/RunRadar.py" --raw-dir Data/Jobs/Raw/<YYYY-MM-DD>`

   Language and `target_roles` come from `Config.yaml` unless you pass `--language` or `--roles "Role A,Role B"` (for ad-hoc role queries). If the script exits non-zero, stop and fix the count error.
5. After a successful run, write `last_end` in `Data/Scan Cursor.json`. The script also writes `Data/Jobs/Discuss <date>.json` and `Data/Logs/Radar <date>.json` / `.md`.
6. Open the JD for every job in the discuss file. Fill `company_summary` and `role_summary` in that file: one short, direct line each (what kind of company it is; what the role mainly does). Do not invent facts that are not in the JD or the ad.
7. Render the list the user will see:

   `python "Skills/2 Radar/Scripts/RenderDiscuss.py" --file Data/Jobs/Discuss <date>.json`

   The script fails if a summary is missing, has more than one line, or is longer than about 40 Chinese characters or 25 English words. Shorten and rerun until it exits 0.
8. Show the printed report to the user (numbered from 1). Do not show already-applied, already-rejected, or hard-no items. Do not print partial-match notes in the list; they stay in the log. If `needs_ai=true`, raise that when talking to the user.

## User-facing format

Printed by `RenderDiscuss.py`:
- Header: `{Weekday}岗位清单（MM-DD HH:MM 至 MM-DD HH:MM）`, `扫描：N 封邮件，去重后 M 个岗位`, and the four counts (`完全符合` / `不符合` / `模棱两可` / `已投/已跳过`).
- Two groups (`以下是完全符合要求的：` and `以下是模棱两可的：`, or `Exact matches:` / `Borderline matches:`; `无` / `None` when empty), numbered continuously with two digits and a dot (`01.`, `02.`, ...):

```
[01. Company, Title, Location](link)（模棱两可原因，仅模棱两可组显示）
公司：...
岗位：...
```

The script localizes labels and ends with `投哪几个？` (`Which ones would you like to apply for?`). Do not alter or reformat this output by hand.

## Scripts

Lower-level scripts, if you need to debug a stage:

- `Scripts/GetWindow.py`
- `Scripts/ScanEmail.py --raw-dir ...`
- `Scripts/ParseJobs.py --raw-dir ...`
- `Scripts/Dedupe.py --raw-dir ...`
- `Scripts/Classify.py --jobs jobs.json`
- `Scripts/VerifyCounts.py --log "Data/Logs/Radar <date>.json"`
- `Scripts/RenderDiscuss.py --file "Data/Jobs/Discuss <date>.json"`

Parsers cover SEEK, LinkedIn, and Indeed HTML, plus a generic fallback. Dedupe uses a job id from the URL when present, otherwise a normalised company+title key, against the tracker and earlier radar logs.

## Four categories (they must sum to the unique job total)

1. Decided — applied: already in the tracker as Applied or later.
2. Decided — not applying: already Rejected or Skipped.
3. Undecided — clearly does not match: fails a hard rule from `Profile/Job Filters.md`, or the title is clearly unrelated to every `target_roles` entry (`rule_id=role_mismatch`). The log records `rule_id` and `reason`. These are not shown to the user.
4. Undecided — basically matches: everything else. Only new items (`shown=true`) go to the user. In-progress tracker duplicates stay in this category but `shown=false`. A title that only partly matches the target roles (shared generic words or a different seniority) stays here with a note. Ambiguous requirements are sent to the user with `needs_ai=true` for a JD read.

## Assistant judgement (not code)

- Fetching mail and saving raw files.
- Opening each discuss-list JD and writing the two summary lines.
- Reading a JD when `needs_ai` is set (for example, whether the role is regularly on site).
- Explaining borderline jobs. Never drop a close match silently.
