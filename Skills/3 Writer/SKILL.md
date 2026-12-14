---
name: 3 Writer
description: Checks and builds the tailored CV PDF, Cover Letter PDF, and application email draft.
---

# 3 Writer

Draft the tailored CV, the Cover Letter, and (when needed) the application email for one picked job at a time. Structure and tone follow `Profile/Cover Letter Rules.md`, `Profile/Cover Letter Config.yaml` (if present), and `Profile/Application Email Draft.md`. Facts come only from `Profile/CV.yaml`, `Profile/Resume.docx` / `Profile/Resume.pdf`, and `Profile/Applicant Profile.md`. Do not invent experience. Do not name a previous employer in the letter body; write "at my last company".

Both the CV layout and the Cover Letter template are fixed in code. Do not write or edit PDFs by hand, and do not rewrite experience bullets. If `Profile/Resume.docx` exists, `MakePDF.py` clones and edits the `.docx` XML in-place (preserving 100% of the user's original layout) and converts it to PDF; otherwise it renders the PDF using `Profile/CV.yaml` and its `style:` settings. The assistant only supplies semantic judgement in `Outline.json`; deterministic code validates, reorders, renders the chat review, and generates the final clean files.

## CV tailoring boundary (strict)

The master CV lives at `Profile/CV.yaml` (never overwrite it). For each job, only three areas change:

1. **Summary**: rewritten as a single 3–4 sentence paragraph tailored to the role (grounded in master CV facts).
2. **Skills**: placed directly below Summary; groups ordered `hard_skill_groups → role_skill_groups → remaining groups in master order`; within each group, exact JD-named items (`bold_skills`) are bolded and moved to the front. Group labels are never bolded.
3. **Experience bullets**: section and entry order never change. Only pass 1-based bullet numbers in `pinned_bullets` (`entry_id -> [indices]`); code copies bullet text verbatim from `Profile/CV.yaml`, pins matched bullets to the top (preserving relative order within pinned and unpinned groups), and never bolds bullet text.

## Flow, in order

1. User has picked the job (Status=Picked). If `ConfirmPicks.py` has not already done this, set Status=Drafting and create `Data/Cover Letter/<No> <Short Company>/`.
2. **Check writing memory first** before drafting:

```
python "Skills/3 Writer/Scripts/WritingMemory.py" list
```

   Reuse previously approved Cover Letter skill bullets, strongest skill, and CV summary patterns when they match the new role, and follow every standing rule in `Data/Memory/Preferences.md`. Whenever the user states a standing writing preference during review, record it immediately:

```
python "Skills/3 Writer/Scripts/WritingMemory.py" add-pref --rule "..." --source "<No> <Company>"
```

3. Fill `Data/Cover Letter/<No> <Short Company>/outline.json` with:
   - `company`, `job_title`, `job_no`, `degree`, `school`, `name`, `city` (use the ad's `Suburb STATE`, e.g. `Fairfield VIC` or `Glen Waverley VIC`, falling back to city only if missing), `date`
   - `job_description`: three concise lists (`hard`, `role`, `general`), short phrases only, no parenthetical notes or status words (such as `met` or its localized equivalent)
   - `cv`:
     - `summary`: 3–4 sentence tailored summary
     - `hard_skill_groups`: list of skill group IDs matching hard requirements
     - `role_skill_groups`: list of skill group IDs matching role requirements (no overlap with `hard_skill_groups`)
     - `bold_skills`: list of exact skill item names (or `{group_id: [items]}`) explicitly mentioned in the JD
     - `pinned_bullets`: `{entry_id: [1-based bullet indices]}` for JD-matched bullets to pin to the top
   - `skills`: exactly 3 Cover Letter skill objects (`name`, 3–4 sentence `bullet`, or `fixed: true` to reuse a standing paragraph from `Profile/Cover Letter Config.yaml` / `Writing Bank.json`). Each `bullet` must state **concrete past facts only** (employer/project context, scale, and measurable result—never end with generic filler such as `"This experience would help me support..."`).
   - `strongest`: Cover Letter strongest skill (`name`, 3–4 sentence `bullet` or `fixed: true`, must not start with `At my last company`; plus `closing`: a role-specific 1–2 sentence closing naming the JD's concrete tasks and how this skill saves labour costs / improves efficiency—never generic `"from day one"`).

   Run the chat review renderer (do **not** generate any PDF during review):

```
python "Skills/3 Writer/Scripts/RenderOutline.py" --input "Data/Cover Letter/<No> <Short Company>/outline.json" --cv "Profile/CV.yaml" --output "Data/Cover Letter/<No> <Short Company>/outline.md"
```

   Optionally pass `--jd "<raw jd file>"` so code verifies every bolded skill item actually appears in the JD, and `--banned "<Previous Co>"` for banned names. You may also include optional card fields in `outline.json`: `skipped_notice`, `warnings`, `cv.experience_order_note`, `skills[i].fixed`, `strongest.fixed` + `strongest.closing`, and `notes`.

   **Mandatory**: Paste the **entire** stdout of `RenderOutline.py` directly in chat (never replace it with a file link or a 2-line summary). Wait for OK. If the user wants changes, edit `outline.json` and rerun `RenderOutline.py`. Do not rewrite the review by hand.

4. Once the user replies `定稿` / `finalize` (one-step sign-off), generate both clean (unhighlighted) PDFs and mark `Approved` with one command:

```
python "Skills/3 Writer/Scripts/MakePDF.py" --input "Data/Cover Letter/<No> <Short Company>/outline.json" --cv "Profile/CV.yaml" --banned "Previous Co"
```

   Output files in `Data/Cover Letter/<No> <Short Company>/`:
   - `CV - <Short Company>.pdf` (clean tailored CV, no highlighting; inline `(Point X in ...)` citations are stripped automatically)
   - `Cover Letter - <Short Company>.pdf` (strictly 1 page)

   Write an application email only when Application Method is `Email` (not for Platform or Official Website). The script runs `check_cv` and `check_letter`, sets Status=Approved, updates `Data/Pending.md` and `Writing Bank.json`, and prints the next-step options plus file paths. Show that printed message as-is. If `shortcut_dir` is not yet set in `Config/Config.yaml` (and the client has local filesystem access), offer the unified output shortcut once using `Guides/Workflow Script CN.md` / `Workflow Script EN.md`. Do not start filling a form or writing the next job until the user chooses.

   If the command exits non-zero, fix `Outline.json` (or `Profile/CV.yaml`) and run it again. Do not patch either PDF by hand.

## Master CV validation (init or update)

Whenever `Profile/CV.yaml` is created or updated, validate it with:

```
python "Skills/3 Writer/Scripts/ValidateCV.py" --cv "Profile/CV.yaml"
```

`MakePDF.py` uses reportlab (see `Requirements.txt`). Helvetica is used so PDFs render identically on Mac, Windows, and Cloud Run.

## CV and cover letter together

Separate from the Outline.json flow above, this path tailors `CV Template/CV.yaml` and writes a highlighted CV. Do not hand-build the files. Put the judgement in one JSON or YAML file and run:

```
python "Skills/3 Writer/Scripts/BuildDocuments.py" --folder "Data/Cover Letter/<No> <Short Company>" --choices "<that file>"
```

The script writes `CV - <Company> (Highlighted).pdf` and `Cover Letter - <Company>.pdf`. Field names, order rules, and what the command rejects are in `Skills/3 Writer/README.md`. If it exits non-zero, fix the choices file and run it again. Do not patch the PDF, the CV yaml, or the letter text by hand.

## Assistant judgement (not code)

For the outline / master-CV pipeline (`Outline.json`, `MakePDF.py`):

- Breaking down the JD into `hard`, `role`, and `general` short phrases.
- Writing the tailored `cv.summary`, choosing `hard_skill_groups` / `role_skill_groups` / `bold_skills`, and picking `pinned_bullets` indices from `Profile/CV.yaml`.
- Choosing which CV facts become Cover Letter Skill 1–3 and Strongest skill, and writing those bullets in `Outline.json`.
- Extracting `Profile/CV.yaml` from `Profile/Resume.pdf` during init and asking the user to confirm it.

For the highlighted-document pipeline (`BuildDocuments.py`):

- Which ad requirements to list, which resume facts become Skill 1–3 and the strongest skill, and the wording of each JSON bullet.
- The Summary sentences, which skill rows match hard requirements vs the role, which skill items the ad names, and which experience bullets match the ad.
- Putting `degree`, `school`, `name`, and `city` into the JSON from the resume and profile.
