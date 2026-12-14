# Outreach contact rules

If `outreach_enabled` is `false`, do not look for contacts. Otherwise follow `outreach_contact_requirements` in `Config.yaml`. The full judgement method is in `SKILL.md`. The draft template is `Profile/Outreach Draft.md`. Attachments are the init-set files `Profile/Resume.pdf` and `Profile/Outreach Attachment.pdf` when they exist. LinkedIn sending follows `linkedin_inmail`; do not ask again.

City and discipline come from `outreach_city` / `outreach_discipline`, or are inferred from `Profile/Job Filters.md` and the job title. Do not hard-code a city or a discipline.

User-facing notices always come from the scripts: `PresentContacts.py`, `MakeDraft.py`, `ConfirmContacted.py`, and `RecordReplies.py`. Do not paste the email or LinkedIn body into the chat.

## Bottom line

- Only contact people who can influence a hiring decision
- Do not treat HR, Talent, recruiters, People & Culture, or Early Careers as outreach contacts
- At companies of more than 1000 people, do not pick an owner or director
- If no suitable person is found, write "Not found". Do not guess names, invent emails, or fall back to HR
- At most two contacts per company; anyone else is a backup
- Skip recruitment agencies and councils or government bodies
- When headcount is unknown, use the under-200 rules
- When there is no public email, default to LinkedIn
- Attach the init-set files to emails and LinkedIn InMails; if a connection request is sent first, attach the files only in the message after the user says it was accepted
- There is no separate draft-confirmation step
- Email: save a draft in the user's mailbox and do not send it; the user sends it
- LinkedIn: open LinkedIn in the signed-in browser and follow `linkedin_inmail`
