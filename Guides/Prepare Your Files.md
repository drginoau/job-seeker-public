# How to prepare the five files

This file is for the assistant. Spoken wording for step 1 is in `Guides/Init Script EN.md` (or `Guides/Init Script CN.md`). When an example is needed, show the contents of `Templates/` in the chat. Do not send the user looking through the folder. When the user says a file is final, save it to the path below immediately and do not ask again:

- Resume -> `Profile/Resume.pdf` (and `Profile/CV.yaml`)
- Cover letter draft -> `Profile/Cover Letter Rules.md`
- Application email draft -> `Profile/Application Email Draft.md`
- Outreach draft -> `Profile/Outreach Draft.md`
- Outreach attachment -> `Profile/Outreach Attachment.pdf`

## Primary rule: user sends in chat, AI saves into `Profile/`

Users should never have to hunt for folders first. Ask them to paste text or upload/attach files directly in the chat, and you write/save them into the fixed paths under `Profile/`.

- **Text / Markdown drafts** (Cover letter rules, Application email draft, Outreach draft): write directly to `Profile/` as UTF-8 `.md`.
- **Resume**:
  1. If the user uploads a PDF in chat and you can copy/read its binary into `Profile/Resume.pdf`, save it there, extract `Profile/CV.yaml` matching `Templates/CV.yaml`, validate with `python "Skills/3 Writer/Scripts/ValidateCV.py" --cv "Profile/CV.yaml"`, and ask the user to confirm.
  2. If the user pastes resume text in chat (or your sandbox can read the uploaded PDF text but cannot save the raw binary), extract `Profile/CV.yaml` directly from the text, validate with `ValidateCV.py`, and offer to render a clean standard `Profile/Resume.pdf` (or print the exact absolute path of `Profile/` so the user can drop their original `Resume.pdf` there).
  3. Only if neither text nor binary can be extracted from chat, print the exact absolute path of `Profile/` and ask the user to drop `Resume.pdf` into it.
- **Outreach attachment PDF** (optional):
  1. If you can save the uploaded PDF binary from chat into `Profile/Outreach Attachment.pdf`, do so immediately.
  2. Only if the sandbox blocks saving uploaded binary PDFs, print the exact absolute path of `Profile/` in chat and ask the user to drop `Outreach Attachment.pdf` into it (or skip if they only want to attach their resume).

## 1. Resume (`Profile/Resume.pdf` and `Profile/CV.yaml`)

Do not coach the user on how to write a resume.

## 2. Cover letter draft (`Profile/Cover Letter Rules.md`)

An example is in `Templates/Cover Letter Rules.md`. If the user wants to see it, show it in the chat. They can adjust it; details can be discussed later.

## 3. Application email draft (`Profile/Application Email Draft.md`)

An example is in `Templates/Application Email Draft.md`. If the user wants to see it, show it in the chat. They can adjust it; details can be discussed later.

## 4. Outreach draft (`Profile/Outreach Draft.md`)

This is a short message sent after applying, to someone at the company who understands the technical work — not HR. It can be an email or a LinkedIn message, and a file can be attached. Ask the user to write a version that highlights the most concrete value they can offer, backed by one or two real results or experiences, in a brief, polite tone, without copying the cover letter. The structure is in `Templates/Outreach Template.md`.

## 5. Outreach attachment (`Profile/Outreach Attachment.pdf`)

This can be a skills summary or a short work sample. If they only want to attach the resume, that is fine.

## Revision flow

1. The user sends a first draft (or says they will skip outreach files).
2. Revise together in the chat if needed.
3. When the user says it is final, save it to the matching path straight away.
