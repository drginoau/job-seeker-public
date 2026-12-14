# job seeker

Read this first. This is the main guide for an AI assistant (Codex or Claude). This folder is a complete job-search skill pack. Whenever a step can be done in code, run `Skills/*/Scripts/` (logic lives in `Lib/`). Do not improvise it in a prompt.

In init step 0, ask the user to choose Simplified Chinese or English. Spoken wording for that greeting is in `Guides/Init Script CN.md` (bilingual) and `Guides/Init Script EN.md`. After the user chooses, speak only that language. Use `Guides/Init Script CN.md` / `Guides/Init Script EN.md` for init and `Guides/Workflow Script CN.md` / `Guides/Workflow Script EN.md` for daily runs, outputting `verbatim` blocks word-for-word. The other product guides and templates are English; read them and explain in the user's language. Never show both languages side by side after step 0.

## What this is

- A semi-automated job-search workflow for AI assistants: daily job-alert screening, per-job tailored CV & Cover Letter generation, pre-submit form filling, and optional technical outreach, with strict human approval gates at every step.
- Five skills:
  1. `1 Manager`: orchestration, gates, and the tracker
  2. `2 Radar`: shortlists jobs only from job-alert and recommended-job emails
  3. `3 Writer`: builds a tailored CV PDF and a 1-page Cover Letter PDF per job (full review card shown in chat first, clean PDFs generated and approved in one step on sign-off)
  4. `4 Apply`: fills the application in the browser and stops before Submit
  5. `5 Outreach`: drafts messages to technical contacts (email is saved for the user to send; LinkedIn is sent in the browser); can be turned off
- Progress is stored in `Data/Tracker.xlsx` (English headers). Materials are stored in folders named `<No> <Short Company>`.
- The user's files live under `Profile/` with fixed names. Do not ask for paths.
- Entry points: `AGENTS.md` (Codex/Antigravity) and `CLAUDE.md` (Claude), both of which point here. For setup and updates across ChatGPT, Claude, Antigravity/Gemini, xAI Grok, Meta AI Muse, and Cursor, see `Installation and Update CN.md` and `Installation and Update EN.md`.

## How to start after downloading

1. See `Installation and Update CN.md` or `Installation and Update EN.md` for your AI app (Remote MCP Cloud Mode or Local Python Mode).
2. In Local Python Mode: install Python 3 and `python -m pip install -r Requirements.txt`.
3. Open this folder in your AI assistant and tell it: "Please read the entry file in this folder and help me initialize job seeker."

The assistant follows steps 0 to 9. Spoken wording is in `Guides/Init Script EN.md` (or `Guides/Init Script CN.md`). When an explanation or example is needed, the assistant reads `Guides/` and `Templates/` and tells the user in the chat. Do not send the user looking through the folder.

## Install

Dependencies are listed in `Requirements.txt` (`openpyxl`, `reportlab`, `PyYAML`). Install with `python -m pip install -r Requirements.txt`.

1. Place this folder (Mac or Windows).
2. Install Python 3 (see Cross-platform).
3. Install the dependencies.
4. Open this folder, have the assistant read this README, and start init.
5. When upgrading, replace only product files such as `Skills/` and `Guides/`. Do not overwrite `Data/` or `Profile/`.

## Init wizard

On first use, follow steps 0 to 9. Wording is in `Guides/Init Script EN.md` or `Guides/Init Script CN.md` (after the language is chosen, use only that language and send `verbatim` blocks word-for-word). Wait for the user's OK at every step, except that when they say a file is final (or finalize), save it immediately. Explanations and examples are given in the chat. Do not ask the user to find files themselves.

### Step 0: Greeting, introduction, and language

Greet the user, then briefly introduce job seeker: checking job emails each day, shortlisting roles, drafting cover letters, filling applications up to (but not including) submit, and optional outreach. Wait for the user's OK at every step. The assistant will not submit an application. For outreach, email drafts are saved for the user to send; LinkedIn messages are sent in the browser using the method chosen later. Then ask the user to choose Simplified Chinese or English, and write it to `language` in `Config.yaml` (`zh` or `en`).

`language` only controls how you talk to the user and which init/workflow wording to use. The tracker stays in English. Application materials follow the language of the role, not the product language. Profile files, job filters, and `Data/Memory/QA.md` and `Data/Memory/Preferences.md` are English only. `Data/Pending.md` has a Chinese and an English starter. Step 0 is bilingual; after that, use only the chosen language. Spoken wording is in `Guides/Init Script EN.md` / `Guides/Init Script CN.md` and `Guides/Workflow Script EN.md` / `Guides/Workflow Script CN.md`.

After the language is chosen, copy the starters to the fixed paths at once (do not overwrite a file the user has already finalized): `Templates/Applicant Profile.md` to `Profile/Applicant Profile.md`; `Templates/Job Filters.md` to `Profile/Job Filters.md`; `Templates/Pending EN.md` or `Templates/Pending CN.md` to `Data/Pending.md`; `Templates/QA.md` to `Data/Memory/QA.md`; `Templates/Preferences.md` to `Data/Memory/Preferences.md`. Write `language` in `Config/Config.yaml`. When filling the config, take comment wording from `Config/Config.example.yaml`. Do not copy example values into the live config if they are only there to show the format.

### Step 1: Prepare the five files

Follow step 1 in `Guides/Init Script EN.md` (or `Init Script CN.md`). Ask the user to paste or upload these five items directly in chat so you can save them into `Profile/` (only print the `Profile/` path as a fallback if your sandbox cannot extract an uploaded binary PDF):

1. Resume (PDF)
2. Cover letter draft
3. Application email draft
4. Outreach draft
5. Outreach attachment (PDF)

After listing them, briefly explain outreach, and say items 4 and 5 are optional. Do not coach the resume. For the cover letter and application email drafts, say an example is ready, they can adjust it, details can wait, and you can show the example in the chat. For the outreach draft, explain what it is, what to emphasise, and what personal content to include, then ask the user to write a version and send it to you. One sentence is enough for the outreach attachment.

When the user says a file is final (or finalize), save it immediately to these paths and do not ask again whether to save:

- `Profile/Resume.pdf` (and extract it into structured `Profile/CV.yaml` using `Templates/CV.yaml`, then validate with `python "Skills/3 Writer/Scripts/ValidateCV.py"` and confirm with the user)
- `Profile/Cover Letter Rules.md`
- `Profile/Application Email Draft.md`
- `Profile/Outreach Draft.md`
- `Profile/Outreach Attachment.pdf`


### Step 2: Fill in the config

Ask one item at a time and write the answers to `Config/Config.yaml`:

- `target_roles`: target jobs, full English titles, at most 10 (for example Graduate Accountant, Junior Engineer)
- `platforms`: the platforms they use
- `connected_email`: the inbox that receives job-alert and recommended-job emails. As soon as they give it, try to connect with the mail access you already have, and confirm by reading the subject of a recent message. If it fails, ask them to connect the inbox first, then try again. Do not continue until this works.
- `application_email`: the email used to apply and to create accounts

Before asking about outreach, explain what it means:

- After applying, look for someone at the company who understands the technical work (not HR)
- You can find their email or LinkedIn profile; the message can be email or LinkedIn, and a file can be attached
- Email: the assistant saves a draft in the mailbox; the user sends it
- LinkedIn: the assistant sends the message in the browser; the InMail method is chosen in the next step
- This is optional and can be turned off entirely

Then ask whether they want outreach, and write `outreach_enabled` (`true` or `false`). If yes, also ask `outreach_contact_requirements`. If no, set it to `false` and do not ask about contact rules or the outreach method.

### Step 3: Outreach method (only if outreach is on)

Wording is in `Guides/Init Script.en.md`. Email needs no extra explanation. For LinkedIn, ask the user to choose one option and write it to `linkedin_inmail`: no InMail (send a connection request first, then wait to be told it was accepted — `connect`); they have InMail (`self`); email the author for a 2-month LinkedIn Sales Navigator free trial with 50 InMails a month (`author`). For `author`, run `DraftAuthorEmail.py`, save the draft in the user's connected mailbox (To: `author_email`), do not send it, and show only the line the script prints. After this, follow the saved method and do not ask again. Skip this step if outreach is off.

### Step 4: Job filters

Ask three questions. Do not lead with industry-specific examples (such as site roles or a particular licence):

1. Which city or region do you want to work in?
2. Do you have PR or citizenship, and what are your work rights?
3. Any other requirements for the role? For example, government roles only.

Then tell the user: if a job does not fully match these but is close, it will not be dropped quietly — it will be brought to them to discuss.

Write the answers to `Profile/Job Filters.md`, in two sections: hard-reject conditions, and conditions to discuss.

### Step 5: Confirm the browser

Wording is in `Guides/Init Script.en.md`. First test a browser you already have (for example the Claude Code Chrome extension, or the Codex built-in browser): open a test page, show the screenshot in the chat, and do not save a file. If that works, use it for Job Alerts and later form filling. Only if it fails, fall back to Playwright MCP (see `Guides/Browser Setup.md`; explain and write the config in the chat — do not send the user to read the guide). Use `Data/Browser Profile` under the product folder as the persistent sign-in directory.

### Step 6: Set up Job Alerts

Wording is in `Guides/Init Script.en.md`. Using the browser confirmed in step 5, set up daily Job Alerts on the user's chosen platforms, sent to `connected_email`, one for each role and the target city. If a login is needed, ask the user to sign in themselves. If alerts already exist, check them and only add the missing ones. Stop at once at a captcha or security prompt. When finished, show the user the alert list on each platform.

### Step 7: Basic profile

Read `Profile/Resume.pdf` first, find what the resume does not already cover, and ask only about the gaps. Write the answers to `Profile/Applicant Profile.md`. Before asking, say that this is private, stored only on this computer, and will not be shared. Common gaps: visa or work rights, a driver's licence, work permits or background checks, when they can start, and whether they can relocate or how far they will commute.

### Step 8: Confirm the schedule

Tell the user the default: run every day, and each time read every job email received the previous day from 00:00 to 23:59 in their local time zone. The pre-filled time is 06:15. This can be changed. Ask: "Would you like to change it?" If not, keep the default. If yes, update `schedule` in `Config.yaml` as they ask.

### Step 9: Set up the schedule

Set it up yourself. Do not ask the user to do it. Prefer a built-in scheduler (for example a Codex or Claude scheduled task); at the appointed time, start in this folder and follow the daily flow. If you do not have one, run:

`python "Skills/1 Manager/Scripts/SetupSchedule.py" --apply`

The script uses `schedule` in `Config.yaml`: launchd on a Mac (cron if needed), Task Scheduler (`schtasks`) on Windows. At the appointed time it starts the assistant CLI in this folder with `Guides/Daily Prompt.md`. You can preview with `--dry-run`. Then tell the user the next run time. If `Data/Tracker.xlsx` is missing, copy it from `Templates/Tracker.xlsx`. In local/desktop environments, ask if they want unified output shortcuts (`Job Seeker Tracker.xlsx`, `Job Seeker Cover Letters`, and `Job Seeker Outreach` when outreach is enabled) created on their Desktop or another folder; if yes, run `python "Skills/1 Manager/Scripts/CreateOutputShortcuts.py" --dest "<folder>"` (or create the local shortcuts directly in Remote MCP mode). In pure cloud-sandbox clients without local filesystem access, skip shortcuts and tell the user to download outputs from the workspace.

## Gates

- Wait for the user's explicit OK before continuing each step.
- Never send a job application. Never click Submit.
- Email outreach is saved as a mailbox draft for the user to send. LinkedIn messages are sent in the browser using `linkedin_inmail`.
- Key gates: job shortlist picks (`2 Radar`), chat draft sign-off before PDF generation and final sign-off after PDFs (`3 Writer`), pre-submit form screenshot review (`4 Apply`), and contact/channel confirmation (`5 Outreach`).
- If the user is not present, write waiting items to `Data/Pending.md` and stop. When they say to continue, start with the tracker and the pending list.

## Cross-platform (Mac and Windows)

This must work the same way on both systems.

- **Paths**: user files use fixed relative paths under `Profile/`. Code uses only `pathlib.Path`. Do not join slashes yourself, and do not call bash, cmd, or PowerShell.
- **Encoding**: text files use UTF-8.
- **Python 3**:
  - Mac: the python.org installer or Homebrew (`brew install python`)
  - Windows: the python.org installer, with Add Python to PATH checked
  - Check installation with `python3 --version` (Mac) or `py --version` (Windows).
- **Schedule**: the default is daily. The assistant sets this up in step 9. Prefer a built-in scheduler; otherwise run `python "Skills/1 Manager/Scripts/SetupSchedule.py" --apply`. The script builds the config with pathlib and runs install commands as argument lists, not hand-written shell. Then tell the user the next run time.

## Folder structure

- `Config/`: init settings
- `Guides/`, `Templates/`: for the assistant to read, then explain in the chat. Init wording is in `Guides/Init Script CN.md` or `Guides/Init Script EN.md`; daily workflow wording is in `Guides/Workflow Script CN.md` or `Guides/Workflow Script EN.md`
- `Profile/`: the user's files (fixed names)
- `Lib/`: shared Python code
- `Skills/`: `1 Manager`, `2 Radar`, `3 Writer`, `4 Apply`, `5 Outreach`, each with `SKILL.md`, `Scripts/`, and `References/`
- `Tests/`: `python -m unittest discover -s Tests`
- `Requirements.txt`: `openpyxl`, `reportlab`, `PyYAML` (`pip install -r Requirements.txt` on Mac or Windows)
- `Data/`: tracker, memory, and generated materials after a run. Tailored CVs, cover letters, and application emails go in `Data/Cover Letter/<No> <Short Company>/`, named `CV - <Short Company>.pdf` and `Cover Letter - <Short Company>.pdf`. Outreach drafts go in `Data/Outreach/<No> <Short Company>/`. Raw ads stay in `Data/Jobs/Raw/`
- There is no `Scripts/` at the repo root

## Memory

- Application Q&A is stored in `Data/Memory/QA.md`, and preference rules in `Data/Memory/Preferences.md`.
- Before asking a question, look it up with `python "Skills/4 Apply/Scripts/AnswerLookup.py" lookup "..."`. When reusing an old answer, say where it came from so the user can check it.
