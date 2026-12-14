---
name: 4 Apply
description: Looks up form answers and fills an application up to, but not including, submit.
---

# 4 Apply

Fill the application, but never submit and never send. Talk to the user in `Config.yaml` `language`, using `Guides/Workflow Script CN.md` / `Workflow Script EN.md` for fixed prompts. User-facing messages at this stage come from the scripts below; show them as-is. Do not write those messages by hand.

Ask the user in the product language (the script prints localized prompts for each unknown field). Fill the form itself in English. If a looked-up answer contains Chinese characters, the script treats it as unknown and asks again; do not type Chinese into an English form.

## Before filling

Look up every form question in `Profile/Applicant Profile.md` and `Data/Memory/QA.md`. If the form questions are known, pass them with repeated `--question`. Otherwise the script uses a standard Platform / LinkedIn set.

```
python "Skills/4 Apply/Scripts/PrepareApply.py" --job-no 002
python "Skills/4 Apply/Scripts/PrepareApply.py" --job-no 002 --question "When can you start?" --question "What is your salary expectation?"
```

This sets Status=Filling, writes `Form Lookup.json` under `Data/Cover Letter/<No> <Short Company>/`, and prints the questions that are still unknown, in the product language. Show that printed ask and wait. After the user answers, save the English answers (keys are the original English form questions) and look up again:

```
python "Skills/4 Apply/Scripts/RecordAnswers.py" --job-no 002 --answer "What is your notice period?=Two weeks" --answer "What is your salary expectation?=65000"
```

This writes `Data/Memory/QA.md` so the same question is not asked again, refreshes `Form Lookup.json`, and prints any remaining unknowns or a short confirmation. Use a returned answer as-is. Leave still-unknown questions blank. Do not record an answer that contains Chinese characters for an English form; the script will refuse it.

Register any new account with `Config.yaml` `application_email`.

## In the browser or mailbox

Use the browser confirmed in init (the assistant's existing browser if it passed the test; Playwright MCP only if that was installed as a fallback). The user should already be signed in if a login was needed.

- Online form: upload the job's tailored CV (`Data/Cover Letter/<No> <Short Company>/CV - <Short Company>.pdf`, falling back to `Profile/Resume.pdf` only if no tailored CV exists) and Cover Letter (`Cover Letter - <Short Company>.pdf`). Fill up to, but not including, Submit. Take a screenshot with the browser tool and show it in the chat. Do not save the screenshot as a file, and do not require a screenshot file before reporting. Stop. If the live site cannot be opened, still do not invent a submission; write a paper stand-in with `ReportApply.py` and tell the user there is no screenshot because the live site was not opened.
- Email application: save a draft with the job's tailored CV (`CV - <Short Company>.pdf`) and Cover Letter (`Cover Letter - <Short Company>.pdf`) attached. Do not send.

## Report, per job

```
python "Skills/4 Apply/Scripts/ReportApply.py" --job-no 002
```

This sets Status=Ready to Submit (or Draft Saved when Application Method is Email) and prints the localized pre-submit report (filled / registered and filled / draft saved) plus only the items still blank after the user has answered. It does not list items already filled from the file, and it does not mention or write a screenshot file. Show that printed report as-is, together with the screenshot already shown in the chat. Application Method stays one of `Platform`, `Official Website`, or `Email`.

After the user says they have submitted:

```
python "Skills/4 Apply/Scripts/ConfirmApplied.py" --job-no 002
```

This sets Status=Applied (Applied=Yes, and Applied Date if not given) and prints the confirmation. Show it as-is.

## Assistant judgement (not code)

- Driving the browser or the mail draft window.
- Mapping a form field to a looked-up answer when the wording is close but not exact (the script already fuzzy-matches; if it returns unknown, ask).
- Translating a user's Chinese reply into an English form answer, confirming it, then passing it to `RecordAnswers.py`.
- Stopping at captcha or verification and asking the user.
