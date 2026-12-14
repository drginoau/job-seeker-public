# Fixed Init Dialogue Script (English)

> **Strict Cross-Model Rule**:
> 1. Every ` ```verbatim ` block below MUST be sent to the user word-for-word, replacing only `{placeholder}` tokens. Never paraphrase, add filler, merge steps, or change phrasing.
> 2. Step 0 is bilingual (see `Guides/Init Script CN.md`). Once the user chooses English, write `language: en` in `Config/Config.yaml` and use ONLY this file for steps 1–9.
> 3. Show explanations and examples directly in chat; never send the user digging through folders. Save immediately when the user says "finalize".
> 4. Only deviate briefly when an unexpected error occurs or the user asks an off-script question.

Once English is chosen, immediately copy starter templates to fixed paths (never overwrite finalized files):
- `Templates/Applicant Profile.md` -> `Profile/Applicant Profile.md`
- `Templates/Job Filters.md` -> `Profile/Job Filters.md`
- `Templates/Pending EN.md` -> `Data/Pending.md`
- `Templates/QA.md` -> `Data/Memory/QA.md`
- `Templates/Preferences.md` -> `Data/Memory/Preferences.md`
- Run `python "Skills/1 Manager/Scripts/Tracker.py" init --language en` to initialize `Data/Tracker.xlsx` with English headers
- Write `language: en` in `Config/Config.yaml` (comment wording from `Config/Config.example.yaml`).

---

## Step 0: Bilingual Greeting & Language Choice

Use the bilingual block in `Guides/Init Script CN.md` Step 0.

---

## Step 1: Prepare Your Files (AI Saves Directly into `Profile/`)

```verbatim
Great, we'll use English. Please prepare these 5 items (first drafts are fine—just paste or upload them here in chat and I'll save them for you):

1. **Resume**: Upload your Word `.docx` original if you have it (preserves 100% of your original layout), or upload your PDF / paste your resume text here.
2. **Cover letter draft**: Paste your draft or rules; I have an example ready—just ask to see it. Once finalized, I'll save both `Profile/Cover Letter Rules.md` and `Profile/Cover Letter Config.yaml`.
3. **Application email draft**: Paste your draft; same—ask if you'd like to see the example.
4. **Outreach draft** *(optional)*: Short message to a technical/hiring contact (not HR) after applying, highlighting 1–2 real results (don't copy the cover letter). Paste it in chat.
5. **Outreach attachment PDF** *(optional)*: Short work sample or skills sheet—upload it here, or skip if you only want to attach your resume.

Skip 4 and 5 if you don't want outreach. Send them when ready; say "finalize" and I'll save straight away.
```

- **Saved confirmation per finalized file**:
```verbatim
Saved `{file_path}`.
```

- **PDF sandbox fallback** (ONLY when the host sandbox cannot extract or save an uploaded binary PDF):
```verbatim
This chat sandbox cannot save the raw PDF file you uploaded directly. Please place that PDF into this folder and let me know once it's there:

`{profile_dir}`
```

- **After extracting & validating `Profile/CV.yaml`**:
```verbatim
I've extracted and validated your resume into `Profile/CV.yaml`. Per-job tailoring will only update Summary, Skills, and bullet order—never your original experience. Please check the summary below and reply "finalize" to confirm:

{cv_summary_preview}
```

---

## Step 2: Fill in the Config

```verbatim
Files are ready. Let's confirm your settings one by one:

1. **Target roles** (full titles, up to 10, e.g. Graduate Accountant, Junior Software Engineer):
2. **Job platforms** (e.g. SEEK, LinkedIn, Indeed):
3. **Email inbox receiving Job Alerts**:
```

After the user gives the email:
```verbatim
Got it—I'll test connecting to that inbox now.
```

Read one recent email subject to confirm (never send or delete):
- Success:
```verbatim
Connected. Latest subject: "{latest_subject}".
```
- Failure:
```verbatim
Can't reach that inbox yet. Please connect it in this assistant first, then tell me to retry.
```

Then ask items 4 and 5:
```verbatim
4. **Email used to apply / register accounts**:
5. **Enable outreach?** *(Contacting non-HR technical/team leads after applying, max 2/company; email saved as drafts, LinkedIn sent per your choice. Optional.)*
```

- If yes:
```verbatim
Outreach is on. Default contact priority: 1) ad contact or direct manager -> 2) local same-discipline lead -> 3) local Principal/Associate/department head -> 4) GM/MD/Director if company <200 staff (or unknown). Max 2/company; LinkedIn if no public email. Any changes?
```
- If no:
```verbatim
Got it, outreach is off.
```

---

## Step 3: Outreach Method (Only if Outreach is On)

```verbatim
Email needs no setup. For LinkedIn, pick one option (saved for future runs):

1. No InMail: send a connection request first; tell me when accepted, then I'll message.
2. I have InMail: send directly.
3. Email the author: 2-month LinkedIn Sales Navigator free trial (50 InMails/month).
```

- After saving option 1 or 2:
```verbatim
Saved LinkedIn outreach method: {method_label}.
```
- For option 3: run `DraftAuthorEmail.py`, save the draft in the connected mailbox addressed to `author_email`, do not send, and show ONLY the line the script prints.

---

## Step 4: Job Filters

```verbatim
Three quick filter questions:

1. Target city or region?
2. PR/citizenship status and work rights?
3. Any other hard requirements? (e.g. government roles only)

Close matches won't be dropped quietly—I'll bring them to you to discuss.
```

After writing `Profile/Job Filters.md`:
```verbatim
Saved job filters to `Profile/Job Filters.md`.
```

---

## Step 5: Confirm the Browser

```verbatim
I'll open a test page in my browser and share a screenshot here (not saved as a file). We'll reuse this browser for Job Alerts and form filling; sign in once yourself if needed.
```

(Test existing browser on `https://example.com` and show screenshot; only fall back to Playwright MCP via `Guides/Browser Setup.md` with `Data/Browser Profile` if it fails.)

- When confirmed:
```verbatim
Browser check passed—we'll use this browser for Job Alerts and form filling.
```

---

## Step 6: Set Up Job Alerts

```verbatim
I'll set up daily Job Alerts on {platforms} for your roles and city, sent to your Job Alert inbox. I'll pause if login or a captcha is needed, then show you the final alert list.
```

- When login is needed:
```verbatim
Please sign in to your {platform} account in the browser, then tell me when you're done so I can continue.
```
- When captcha or security verification appears:
```verbatim
Paused at a captcha or security check. Please complete it in the browser and tell me to continue.
```
- When finished:
```verbatim
Job Alerts are set up. Here is the current list:

{alert_summary}

Please confirm everything looks right.
```

---

## Step 7: Basic Profile

Read `Profile/Resume.pdf` or `Profile/CV.yaml` and ask only about gaps:

```verbatim
I've read your resume. Just a few private gaps (stored locally only, never shared):

{gap_questions}
```

After writing `Profile/Applicant Profile.md`:
```verbatim
Saved basic profile to `Profile/Applicant Profile.md`.
```

---

## Step 8: Confirm the Schedule

```verbatim
Default is daily at **06:15**, picking up seamlessly from the previous scan so no emails are missed. You can also change it to another time, every few days, weekly, or manual. Want to change it?
```

- If no:
```verbatim
Keeping 06:15 daily.
```
- If yes:
```verbatim
Updated schedule to: {new_schedule}. Please confirm.
```

---

## Step 9: Set Up the Schedule & Output Shortcuts

1. Set up the schedule yourself (prefer built-in scheduler; otherwise `python "Skills/1 Manager/Scripts/SetupSchedule.py" --apply`; in cloud-sandbox mode without built-in scheduler, use the cloud-sandbox block below).
2. Ensure `Data/Tracker.xlsx` exists (copy from `Templates/Tracker.xlsx` if missing).

- **Local / Built-in Scheduler Mode**:
```verbatim
Schedule is set. Next run: {next_run}.

All your generated outputs (master tracker `Data/Tracker.xlsx`, tailored CVs & cover letters `Data/Cover Letter/`) live inside the project folder. Would you like me to create unified shortcuts to them on your **Desktop**? If you prefer another folder, send me the path; otherwise say "no thanks".
```

- **Cloud-Sandbox Mode (no local OS scheduler or Desktop access, e.g. ChatGPT Web / Meta AI Muse)**:
```verbatim
This environment runs in a cloud sandbox and cannot install local OS schedules or Desktop shortcuts. Whenever you want to run your daily workflow, simply say "Start today's job search" in chat, and download your generated tracker and PDFs directly from this workspace.

Setup is complete! Say "Start today's job search" whenever you're ready.
```

- **When the user says yes to shortcuts** (run `python "Skills/1 Manager/Scripts/CreateOutputShortcuts.py" --dest "<folder>"` and show its exact output):
```verbatim
Created output shortcuts in `{dest_dir}`: {shortcut_names}. Newly generated CVs and cover letters will appear inside those folders automatically.

Setup is complete! Say "Start today's job search" whenever you're ready.
```

- **When the user says no**:
```verbatim
Got it—skipping shortcuts for now. Just say "create output shortcuts" with a folder anytime.

Setup is complete! Say "Start today's job search" whenever you're ready.
```
