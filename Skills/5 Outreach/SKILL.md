---
name: 5 Outreach
description: Filters contacts and prepares outreach messages. Email is drafted; LinkedIn is sent in the browser.
---

# 5 Outreach

Only run when `Config.yaml` `outreach_enabled` is true, and only after the job is Applied. Talk to the user in `Config.yaml` `language`, using `Guides/Workflow Script CN.md` / `Workflow Script EN.md` for fixed prompts. User-facing messages at this stage come from the scripts below; show them as-is. Do not write those messages by hand. Do not show the email or LinkedIn message body in the chat.

There is no draft-confirmation step. For email: create a draft in the user's mailbox, attach the job's tailored CV (`Data/Cover Letter/<No> <Short Company>/CV - <Short Company>.pdf`, falling back to `Profile/Resume.pdf` if no tailored CV exists) and `Profile/Outreach Attachment.pdf` when it exists, and do not send it; the user sends it. For LinkedIn: open LinkedIn in the user's browser (they should already be signed in) and follow `linkedin_inmail` in the config, without asking again: `self` or `author` — send the InMail and attach those same files; `connect` — send a connection request first (no attachment). When the user says the request was accepted, send the message and attach the files then. Never submit a job application.

When there is no public email, default to LinkedIn. When company headcount is unknown, use the under-200 rules.

## Fixed rules (do not change)

- Do not contact HR or recruiters (also skip Talent, People & Culture and Early Careers).
- At most two contacts per company. The tracker has Contact 1 and Contact 2 only; there is no Contact 3 group. Anyone else who ranks is a backup only.
- Skip recruitment agencies and councils.
- If no suitable contact is found, the script prints its localized "not found" message. Do not fall back to HR. Do not guess names or invent emails.

## How to judge a discipline lead and a local office head

Use the job's discipline and the user's city from the product config (and `Profile/Job Filters.md`), not a hardcoded field or city. The script ranks the contacts you pass it. Research is still assistant judgement; every contact must have a source link.

### 1. Sources, ranked by trust

Every contact needs a source link.

- The job ad itself: a named contact or “reporting to …”.
- The company website’s Team, About and Leadership pages, and its press releases.
- The LinkedIn company People page, then each person’s profile for current title, location and history. View only, no actions.
- Personal posts, industry news and speaker bios. Use these only as extra evidence. Use an email only when it is published.

Pass what you found into `PresentContacts.py`, including `title`, `location` when known, `linkedin` or another `source` / `source_url`, and `named_in_ad=yes` when the person is named in the ad or is the direct manager.

### 2. Title keywords (encoded in the script)

- Discipline: `<discipline> Engineer` or `Manager`, Engineering Manager, Section or Team Leader, Principal, Associate, Business Group Leader, Discipline Lead. For estimating roles, also Estimating Manager and Senior Estimator/Team Lead. `<discipline>` comes from `outreach_discipline` or `discipline` in `Config.yaml`, or is inferred from the job title and `target_roles`.
- Local office: the profile says `<city>` or `<state>`, or the title has the state, “`<City> Office`”, State Manager, Regional Manager or Office/Branch Manager. `<city>` comes from `outreach_city` or `city` in `Config.yaml`, or from the target city in `Profile/Job Filters.md`.
- Exclude Talent, Recruiter, HR, People & Culture and Early Careers. At companies over 1000 people, do not pick owners or directors.

### 3. Ranking (encoded in the script)

1. The contact named in the ad, or the direct manager.
2. The local office, same-discipline team lead.
3. A local Principal or Associate, or a higher department head.
4. At small companies (under 200 people, or when headcount is unknown), the GM, MD or Director.

Within a tier, prefer people in the city, with the closest current title, who can be verified on a public LinkedIn. Keep at most 2 contacts; the rest are backups written to `contacts.json`.

### 4. Not found

If nothing matches, or the current title or location can’t be verified, or only HR or (at a large company) executives are found, the script prints its localized "not found" message. Don’t guess names or invent emails. Drop a tier, or report it to the user.

## Research (assistant, read-only, no real contact yet)

Follow the sources above. Go slowly. Stop at verification or a captcha and ask the user. Also collect website, LinkedIn, address, short bullets on the main business, and headcount if shown. Do not message anyone yet.

Then run the filter and print the ask:

```
python "Skills/5 Outreach/Scripts/PresentContacts.py" --job-no 002 --size 80 --website "..." --linkedin "..." --address "..." --business "..." --contact "name=Jordan Hale|title=Director|location=Sydney, NSW|email=jordan.hale@example.com|linkedin=..." --contact "name=Priya Nair|title=Engineering Lead|location=Sydney, NSW|linkedin=..." --contact "name=Sam Ortiz|title=HR Manager|email=hr@example.com"
```

This skips agencies, councils, HR and recruiters, ranks and keeps at most two contacts, writes company facts to the tracker (address without state or postcode), writes `Data/Outreach/<No> <Short Company>/contacts.json` (including backups and attachment paths), and prints the contacts found plus the question of whom to contact and whether to use LinkedIn or email. Show that printed ask and wait.

## After the user chooses who and the channel

```
python "Skills/5 Outreach/Scripts/MakeDraft.py" --job-no 002 --your-name "Alex Example" --your-field "software engineering" --contact "name=Jordan Hale|title=Director|channel=Email|email=jordan.hale@example.com" --contact "name=Priya Nair|title=Engineering Lead|channel=LinkedIn|linkedin=..."
```

This fills `Profile/Outreach Draft.md`, writes `Data/Outreach/<No> <Short Company>/outreach-<Short Company>-<Name>.md`, sets Status=Outreach Drafted, and prints only the next action (mailbox draft, LinkedIn InMail, or connection request). Do not paste the message body into the chat. The greeting in the saved file uses the first name only. LinkedIn files have no Subject line. Show the printed text as-is, then do the action it describes, attaching the files listed in `contacts.json`. Do not ask the user to confirm the draft first.

## After it has been sent

For LinkedIn, run this after the message (or, in connect mode, the follow-up after the user says the request was accepted) has been sent. For email, run it after the user says they have sent the draft.

```
python "Skills/5 Outreach/Scripts/ConfirmContacted.py" --job-no 002 --date 2026-11-19 --contact "name=Jordan Hale|title=Director|channel=Email|email=jordan.hale@example.com" --contact "name=Priya Nair|title=Engineering Lead|channel=LinkedIn|linkedin=..."
```

This sets Status=Contacted (Contacted=Yes), writes Contact 1 / Contact 2 (name, title, email or LinkedIn, contact date, contact method), and prints the confirmation. Show it as-is.

## Daily reply check

On the daily run, check the user's mailbox and LinkedIn inbox (view only) for replies to people already marked Contacted, and check whether a pending LinkedIn connection request has been accepted. Then record what you found:

```
python "Skills/5 Outreach/Scripts/RecordReplies.py" --job-no 002 --date 2026-11-19 --reply "name=Jordan Hale|channel=Email|text=Thanks for getting in touch. We would like to invite you to an interview next week. Please let me know your availability." --reply "name=Priya Nair|channel=LinkedIn|text=Thank you for your message. I'm afraid we will not be moving forward, but I wish you all the best."
```

For an accepted connection request:

```
python "Skills/5 Outreach/Scripts/RecordReplies.py" --job-no 005 --reply "name=Chris Rowe|channel=LinkedIn|kind=accepted"
```

The script updates the tracker (Status=Replied, company Replied=Yes, and that contact's Replied / Reply Date) and prints the notice. Show the printed text as-is. If nothing was found for a company, the script prints nothing; do not mention that company. A connection acceptance does not change the tracker; send the pending message, attach the files in `contacts.json`, then run `ConfirmContacted.py`.
