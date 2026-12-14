# Fixed Daily Workflow Script (English)

> **Strict Cross-Model Rule**:
> 1. For every script-owned stage (listed below), **output the script's printed text as-is**. Never rewrite or paraphrase it.
> 2. For all other fixed workflow turns, **use the ` ```verbatim ` blocks below word-for-word**, replacing only `{placeholder}` tokens.
> 3. Only add brief extra explanation when an unexpected error occurs or the user asks a follow-up question.

## 1. Script-Owned Outputs (Show As-Is, Never Rewrite)

- Pick confirmation: `ConfirmPicks.py`
- Discuss job list: `RenderDiscuss.py`
- Chat review draft: `RenderOutline.py`
- One-step finalize (generate PDFs + mark Approved): `MakePDF.py`
- Standalone sign-off (only if needed): `ApproveLetter.py`
- Form unknowns ask: `PrepareApply.py`
- Pre-submit report: `ReportApply.py`
- Applied confirmation: `ConfirmApplied.py`
- Outreach contacts ask: `PresentContacts.py`
- Outreach action prompt: `MakeDraft.py`
- Contacted confirmation: `ConfirmContacted.py`
- Replies notice: `RecordReplies.py`
- Unified output shortcuts: `CreateOutputShortcuts.py`

---

## 2. Fixed Workflow Prompts (Use Verbatim)

### 1. Daily Start & Reconciliation

- **Starting daily run**:
```verbatim
Starting today's job search. Checking pending mailbox and LinkedIn records first.
```

- **Nothing pending / no state changes**:
```verbatim
Reconciliation complete—no new status changes. Scanning today's job emails next.
```

- **When auto-reconciliation confirmed submissions or outreach** (followed by exact script outputs):
```verbatim
Automatically reconciled and updated:

{reconciled_lines}
```

- **When a job stays `Ready to Submit` / `Draft Saved` across cycles**:
```verbatim
These jobs are still marked `{status}` with no confirmation found yet—did you submit them?

{pending_jobs}
```

---

### 2. Resuming `Data/Pending.md`

- **When open pending items exist**:
```verbatim
There is an open item from the last run. Let's handle this first:

{pending_item}
```

---

### 3. Radar (Email Screening)

- **No new emails in window**:
```verbatim
No new Job Alert or recommended-job emails found in this window ({window_start} to {window_end}).
```

- **Borderline jobs with `needs_ai=true`** (append below `Borderline matches:` in `RenderDiscuss.py` output):
```verbatim
Note: Item(s) {job_indexes} had an unclear requirement ({reason}). I checked the JD:
{ai_judgment}
```

---

### 4. Writer (Tailoring CV & Cover Letter)

- **After applying requested edits**:
```verbatim
Updated as requested—here is the revised review:
```
*(Followed immediately by the exact `RenderOutline.py` output.)*

- **When skipping a job without consuming a Job No. (at the top of the next job's review card)**:
```verbatim
{skipped_company} skipped (no Job No. consumed); {next_company} takes {job_no}.
```

- **When a standing writing preference is saved to `Preferences.md`**:
```verbatim
Saved standing preference: "{rule}". I'll follow this for future applications.
```

- **First time generating PDFs if `shortcut_dir` is not yet set in `Config/Config.yaml` (local mode only, ask once)**:
```verbatim
Would you like me to create unified output shortcuts (Master Tracker + Cover Letters folder) on your **Desktop**? Send a different folder path if you prefer, or say "no thanks".
```

---

### 5. Apply (Form Filling — Never Click Submit)

- **Confirming an English translation before saving to `QA.md`**:
```verbatim
I'll fill and save the following English answer—please confirm:

- Question: `{question}`
- English answer: `{english_answer}`
```

- **When platform sign-in is required**:
```verbatim
Please sign in to {platform} in the browser, then let me know so I can continue filling the form.
```

- **When captcha or security verification appears**:
```verbatim
Paused at a captcha or security check. Please complete it in the browser and tell me to continue.
```

- **When the live site cannot be opened**:
```verbatim
The live site could not be opened, so there is no browser screenshot. Recorded offline status:
```
*(Followed immediately by the exact `ReportApply.py` output.)*

---

### 6. Outreach

- **After sending a connection request in `connect` mode**:
```verbatim
Sent a LinkedIn connection request to {contact_name}. Let me know once accepted and I'll send the message and attachments.
```

- **After sending follow-up when connection was accepted**:
```verbatim
{contact_name} accepted the connection request—I've sent the outreach message with attachments.
```

---

### 7. Errors & Session Pause

- **Inbox unreachable**:
```verbatim
Can't reach `{connected_email}` right now. Please reconnect mail access in your AI app and tell me to retry.
```

- **Browser unavailable**:
```verbatim
The browser tool couldn't open the page. Please check the browser connection and tell me to retry.
```

- **User away / saved to `Data/Pending.md`**:
```verbatim
Saved open items to `Data/Pending.md` and paused. Say "continue" when you're back and I'll pick up from here.
```
