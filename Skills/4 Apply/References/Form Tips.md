# Application form tips

Look up answers on file first, then ask; stop before Submit; never submit for the user. User-facing notices always come from the scripts. Ask questions in the product language (for example, "What is your notice period?"). Fill English-only answers on English forms. Screenshots are shown only in the chat and are not saved as files.

- Look up answers and ask about unknowns: `python "Skills/4 Apply/Scripts/PrepareApply.py" --job-no 002`
- After the user replies, save them and look up again: `python "Skills/4 Apply/Scripts/RecordAnswers.py" --job-no 002 --answer "What is your notice period?=Two weeks"`
- Report once the form is filled up to Submit: `python "Skills/4 Apply/Scripts/ReportApply.py" --job-no 002`. The report lists only remaining blanks. It does not list items already filled, and it does not list screenshot paths.
- After the user says they have submitted: `python "Skills/4 Apply/Scripts/ConfirmApplied.py" --job-no 002`

When a new account is needed, use `application_email` in `Config.yaml`. Use the browser confirmed in init step 5.
