---
name: 1 Manager
description: Orchestrates the daily job-search flow, the tracker, pending items, and the daily schedule.
---

# 1 Manager

Orchestrates the daily job-search flow. Never submit an application or send a message. Every stage waits for the user's explicit OK. Numbered lists always start at 1. Talk to the user in `Config.yaml` `language` (`zh` or `en`). The tracker stays English. Profile files and `Data/Memory/QA.md` and `Data/Memory/Preferences.md` are English only. After the language is chosen, use `Guides/Init Script CN.md` or `Guides/Init Script EN.md` for init, and `Guides/Workflow Script CN.md` or `Guides/Workflow Script EN.md` for daily runs—output every `verbatim` block word-for-word. Other guides and templates are English; read them and explain in the user's language. Never show both languages side by side after step 0. When the product language is English, the Cover Letter sign-off word is finalize (also accept final, or the Chinese sign-off word if the user says it).

Init is `README.md` steps 0–9; wording is `Guides/Init Script CN.md` or `Guides/Init Script EN.md`. After the language is chosen, copy the starters to the fixed paths (do not overwrite a file the user has already finalized): `Templates/Applicant Profile.md` → `Profile/Applicant Profile.md`; `Templates/Job Filters.md` → `Profile/Job Filters.md`; `Templates/Pending CN.md` or `Templates/Pending EN.md` → `Data/Pending.md`; `Templates/QA.md` → `Data/Memory/QA.md`; `Templates/Preferences.md` → `Data/Memory/Preferences.md`. Write `language` in `Config/Config.yaml`. When filling the config, take comment wording from `Config/Config.example.yaml`. User files live under `Profile/` with fixed names. Do not ask for paths.

## Status enum (one source, use everywhere)

`Lib/Status.py` / `python "Skills/1 Manager/Scripts/Tracker.py" statuses`

Found → Discuss → Picked → Drafting → Drafts Ready → Approved → Filling → Ready to Submit **or** Draft Saved → Applied → Outreach Drafted → Contacted → Replied. Closed: Rejected, Skipped.

## Daily flow

0. **Reconcile mailbox & LinkedIn first.** Run:

   `python "Skills/1 Manager/Scripts/PendingMailChecks.py"`

   - `apply_inbox` (`Ready to Submit`): check **Inbox** for submission confirmation emails → if found, run `ConfirmApplied.py --job-no NNN --date <YYYY-MM-DD>` automatically and report in one line. If still unconfirmed after a cycle, ask the user briefly.
   - `apply_sent` (`Draft Saved`): check **Sent Mail** → if found, run `ConfirmApplied.py`.
   - `outreach_sent_email` (`Outreach Drafted`, Email): check **Sent Mail** → if found, run `ConfirmContacted.py`.
   - `outreach_linkedin_check` (`Outreach Drafted`, LinkedIn): only when non-empty, open LinkedIn Messaging / Sales Navigator Inbox in the built-in browser to verify if sent (or if a connection request was accepted) → run `ConfirmContacted.py` when sent.
   - `reply_inbox_email` / `reply_linkedin_check` (`Contacted`): check for replies → run `RecordReplies.py`.

1. **Radar.** The assistant fetches Job Alert and post-application recommended-job emails from `connected_email`, previous local day 00:00–23:59 (windows join end-to-end via `Data/Scan Cursor.json`), and saves raw `.eml` / `.html` / `.txt` into `Data/Jobs/Raw/<YYYY-MM-DD>/`. Then run:

   `python "Skills/2 Radar/Scripts/RunRadar.py" --raw-dir Data/Jobs/Raw/<YYYY-MM-DD> --language <zh|en>`

   Show only the printed "jobs to discuss" list (undecided — basically matches). Do not show already-applied, already-rejected, or hard-no items. If the script exits non-zero, stop and fix the count error.

2. **Pick.** User chooses which jobs to apply for. For each chosen job, register it with complete metadata (including `Job URL`, `Existing Materials`, `Required Materials`, `Notes`): `python "Skills/1 Manager/Scripts/Tracker.py" add Company=... "Job Title=..." "Job URL=..." Platform=... "Application Method=Platform" "Existing Materials=CV" "Required Materials=CV, Cover Letter" "Notes=..."`, then `... set --job-no NNN Status=Picked`. If the user skips a job before applying, run `python "Skills/1 Manager/Scripts/Tracker.py" skip --job-no NNN` so the Job No. is released for the next job and the ad is recorded in `Data/Job State.json`. Borderline jobs stay `Discuss` until the user decides. Then run:

   `python "Skills/1 Manager/Scripts/ConfirmPicks.py" --jobs 002 003 004 --indexes 1 2 3`

   Show only the printed confirmation. The script reads the tracker, sets the first job to Drafting, writes the other picked jobs to `Data/Pending.md`, and prints the user-facing text (language from `Config.yaml`). Do not write that confirmation by hand. Do not add the queued jobs to `Pending.md` by hand.

3. **Writer.** Follow `Skills/3 Writer/SKILL.md`. Show the full chat review card from `RenderOutline.py --cv Profile/CV.yaml` directly in chat (never replace it with a file link). Wait for the user to say `定稿` / `finalize` (one-step sign-off), then run `MakePDF.py --cv Profile/CV.yaml` to generate both clean PDFs (CV + Cover Letter; inline `(Point X in ...)` citations are stripped automatically) and mark `Approved`. Do not write either PDF by hand. Do not start 4 Apply or the next job until the user chooses.

4. **Apply.** Follow `Skills/4 Apply/SKILL.md`. Run `PrepareApply.py`, show the printed ask, wait for any missing answers, then run `RecordAnswers.py` to save them to `Data/Memory/QA.md`. Fill up to but not including Submit. Take a screenshot with the browser and show it in the chat; do not save it as a file. Then run `ReportApply.py` and show the printed report. Never click Submit and never send. After the user confirms they submitted, run `ConfirmApplied.py` and show the printed confirmation (Status=Applied).

5. **Outreach** (only if `outreach_enabled` is true). Follow `Skills/5 Outreach/SKILL.md`. Run `PresentContacts.py`, show the printed ask, and wait. After the user chooses who and whether to use LinkedIn or email, run `MakeDraft.py` and show the printed action text. There is no draft-confirmation step. For email, create a mailbox draft and do not send; after the user says they sent it, run `ConfirmContacted.py`. For LinkedIn, open the browser (the user should already be signed in) and follow `linkedin_inmail` in the config: `self` or `author` — send the InMail; `connect` — send a connection request first, wait until the user says it was accepted, then send the message. Do not re-ask the InMail options. After the LinkedIn message has been sent, run `ConfirmContacted.py` and show the printed confirmation (Status=Contacted). A later daily pass runs `Skills/5 Outreach/Scripts/RecordReplies.py`, shows the printed notice, and sets Replied=Yes / Status=Replied / Reply Date when there is a reply.

## Scripts

All scripts use pathlib only. Run them from the product root (or pass `--root`).

| Action | Command |
|---|---|
| Pending mail / LinkedIn checks | `python "Skills/1 Manager/Scripts/PendingMailChecks.py"` |
| Init tracker (bilingual) | `python "Skills/1 Manager/Scripts/Tracker.py" init --language <zh|en>` |
| Add a job | `python "Skills/1 Manager/Scripts/Tracker.py" add Company="Example Co" "Job Title=Role" "Job URL=https://..." Platform=SEEK "Application Method=Platform" "Existing Materials=CV" "Required Materials=CV, Cover Letter" "Notes=..."` |
| Skip unapplied job (release No.) | `python "Skills/1 Manager/Scripts/Tracker.py" skip --job-no 002` |
| Set status / columns | `python "Skills/1 Manager/Scripts/Tracker.py" set --job-no 002 Status="Drafts Ready"` |
| List rows | `python "Skills/1 Manager/Scripts/Tracker.py" list` |
| Backup | `python "Skills/1 Manager/Scripts/Tracker.py" backup` |
| List pending | `python "Skills/1 Manager/Scripts/Pending.py" list` |
| Add pending | `python "Skills/1 Manager/Scripts/Pending.py" add --ask "..." --job-no 002 --status Discuss` |
| Confirm picks / queue the rest | `python "Skills/1 Manager/Scripts/ConfirmPicks.py" --jobs 002 003 004 --indexes 1 2 3` |
| Sign off materials (finalize) | `python "Skills/1 Manager/Scripts/ApproveLetter.py" --job-no 002` |
| Clear pending | `python "Skills/1 Manager/Scripts/Pending.py" clear --id P-001` |
| Preview schedule | `python "Skills/1 Manager/Scripts/SetupSchedule.py" --dry-run --platform darwin` (or `win32`) |
| Install schedule | `python "Skills/1 Manager/Scripts/SetupSchedule.py" --apply` (only on the user's Mac or Windows) |
| Create output shortcuts | `python "Skills/1 Manager/Scripts/CreateOutputShortcuts.py" --dest "<folder>"` |

Tracker rules: `References/Tracker Rules.md`. Lookup previous form answers in `Data/Memory/QA.md` via `Skills/4 Apply/Scripts/AnswerLookup.py` before asking the user again.

## Assistant judgement (not code)

- Wording in the user's language, except the pick confirmation (`ConfirmPicks.py`) and the sign-off next-step message (`ApproveLetter.py`).
- When to ask, when to wait, how to explain a borderline job.
- Init step 2: after the user gives the Job Alert inbox, try to connect with whatever mail access you have, and confirm by reading a recent subject. If it fails, guide the user to connect it and retry before continuing.
- Init step 3: if outreach is on, ask the LinkedIn InMail method and write `linkedin_inmail` (`connect` / `self` / `author`). For `author`, run `Skills/1 Manager/Scripts/DraftAuthorEmail.py`, save the draft to the user's mailbox (To: `author_email`), do not send, and show the printed line. Do not re-ask later.
- Init step 5: test an existing browser first (open a test page and show a screenshot in the chat; do not save a file). Only if that fails, install Playwright MCP as a fallback (`Guides/Browser Setup.md`); explain the config in the chat and write it yourself.
- Init step 6: set Job Alerts in the same browser that passed the test.
- Init step 9: set the daily schedule yourself. Prefer a built-in scheduler (for example a Codex or Claude scheduled task). If you don't have one, run `SetupSchedule.py --apply`. Never ask the user to set it up.
- Fetching mail with whatever access this assistant has, then saving files for the scripts.
