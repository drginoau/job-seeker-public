"""Every user-facing template has both languages; each run uses only one."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from Tests.Support import ROOT

from Lib.Apply import format_applied_confirmation, format_ask_unknowns, format_pre_submit_report
from Lib.Approve import format_after_approval
from Lib.I18n import DOCS, ENGLISH_ONLY_STARTERS, doc_pairs, doc_path
from Lib.Letter import format_pdf_ready_message
from Lib.Outline import render_outline
from Lib.OutreachExt import (
    format_author_draft_saved,
    format_contacted_confirmation,
    format_contacts_found,
    format_outreach_actions,
    format_outreach_disabled,
    format_replies_found,
    format_skip_company,
    render_author_email,
)
from Lib.Pick import format_pick_confirmation
from Lib.Radar import format_review_list, format_run_summary
from Lib.Textutil import contains_cjk

from Tests.TestOutline import SAMPLE

CJK = re.compile(r"[\u3400-\u9fff]")

# English UI sentences that must not appear when the product language is Chinese.
# Fixed English content (Cover Letter review body, quoted replies, company names, links) is allowed.
EN_UI = (
    "I will start preparing the required files now.",
    "Start with the first one:",
    "Tell me what to change, or reply finalize.",
    "The Cover Letter for 002 Riverbank Projects is ready.",
    "Please open it and take a look. Tell me what to change, or reply finalize to approve the final version.",
    "Please tell me who to contact, and whether to use LinkedIn or email.",
    "The tracker Excel has been updated.",
    "has been marked as applied.",
    "I have saved the email to the author in your mailbox drafts",
    "No jobs to discuss.",
    "Every answer needed for the",
    "The Cover Letter for 002 Riverbank Projects is finalized.",
)

# Frozen Chinese wording that must not change.
ZH_UI = (
    "现在开始准备需要的文件。",
    "先写第 1 份：",
    "要改哪里直接告诉我，或回复定稿。",
    "请打开看一下。要改哪里直接告诉我，或回复定稿。",
    "请告诉我：联系谁，用 LinkedIn 还是邮箱。",
    "已更新进度表 Excel。",
    "已记为已投递。",
    "给作者的邮件我已存进你的邮箱草稿箱，不会发送。你决定是否发送。",
    "没有需要讨论的岗位。",
    "的 Cover Letter 已定稿。",
)

CONTACTS = [
    {
        "name": "Priya Nair",
        "title": "Civil Engineering Lead",
        "linkedin": "https://www.linkedin.com/in/example-priya-nair",
        "channel": "LinkedIn",
    },
    {
        "name": "Jordan Hale",
        "title": "Director",
        "email": "jordan.hale@example.com",
        "linkedin": "https://www.linkedin.com/in/example-jordan-hale",
        "channel": "Email",
    },
]

INTERVIEW = (
    "Thanks for getting in touch. We would like to invite you to an interview next week. "
    "Please let me know your availability."
)
DECLINE = (
    "Thank you for your message. I'm afraid we will not be moving forward, "
    "but I wish you all the best."
)


def _pick_rows() -> list[dict]:
    return [
        {"Job No.": "002", "Company": "Riverbank Projects Pty Ltd"},
        {"Job No.": "003", "Company": "Already Applied Demo Co"},
        {"Job No.": "004", "Company": "Rejected Demo Co"},
    ]


def _all_messages(language: str) -> dict[str, str]:
    rows = _pick_rows()
    pdf = Path("/tmp/Data/Cover Letter/002 Riverbank Projects/Cover Letter - Riverbank Projects.pdf")
    return {
        "pick": format_pick_confirmation(rows, language, indexes=["1", "2", "3"], writing_job_no="002"),
        "outline": render_outline(SAMPLE, language),
        "pdf": format_pdf_ready_message("002", "Riverbank Projects Pty Ltd", pdf, language, page_count=1),
        "approve": format_after_approval(rows[0], queued=rows[1:], language=language),
        "contacts": format_contacts_found(
            "002",
            "Riverbank Projects Pty Ltd",
            CONTACTS,
            language,
            website="https://www.example.com/riverbank-projects",
            linkedin="https://www.linkedin.com/company/example-riverbank-projects",
            address="12 Example Street, Richmond VIC 3121",
            business="Civil and structural design for buildings and river works.",
            company_size=80,
        ),
        "replies": format_replies_found(
            "002",
            "Riverbank Projects Pty Ltd",
            [
                {"name": "Jordan Hale", "channel": "Email", "text": INTERVIEW},
                {"name": "Priya Nair", "channel": "LinkedIn", "text": DECLINE},
            ],
            language,
            reply_date="2026-11-19",
        ),
        "actions_email": format_outreach_actions(
            "002",
            "Riverbank Projects Pty Ltd",
            [{"name": "Jordan Hale", "channel": "Email"}],
            language,
            inmail_mode="self",
        ),
        "actions_inmail": format_outreach_actions(
            "002",
            "Riverbank Projects Pty Ltd",
            [{"name": "Priya Nair", "channel": "LinkedIn"}],
            language,
            inmail_mode="self",
        ),
        "contacted": format_contacted_confirmation(
            "002", "Riverbank Projects Pty Ltd", CONTACTS, "2026-11-19", language
        ),
        "skip": format_skip_company("002", "Bright Staffing Partners", "recruitment agency", language),
        "disabled": format_outreach_disabled(language),
        "author_notice": format_author_draft_saved(language),
        "ask_unknowns": format_ask_unknowns("002", "Riverbank Projects Pty Ltd", ["What is your notice period?"], language),
        "ask_ready": format_ask_unknowns("002", "Riverbank Projects Pty Ltd", [], language),
        "pre_submit": format_pre_submit_report("002", "Riverbank Projects Pty Ltd", {}, [], language),
        "applied": format_applied_confirmation("002", "Riverbank Projects Pty Ltd", "2026-11-19", language),
        "radar_summary": format_run_summary(
            {"email_count": 3, "extracted_count": 5, "counts": {"deduped": 4, "shown": 2}},
            language,
        ),
        "radar_empty": format_review_list([], language),
    }


class DocPairTests(unittest.TestCase):
    def test_every_mapped_doc_has_zh_and_en_files(self):
        pairs = doc_pairs()
        self.assertEqual(len(pairs), 4)
        self.assertEqual(set(DOCS), {"Init Script", "Workflow Script", "Pending Template", "Installation"})
        keys_zh = set(DOCS)
        keys_en = set(DOCS)
        self.assertEqual(keys_zh, keys_en)
        for key, zh_rel, en_rel in pairs:
            self.assertTrue((ROOT / zh_rel).is_file(), f"missing Chinese doc for {key}: {zh_rel}")
            self.assertTrue((ROOT / en_rel).is_file(), f"missing English doc for {key}: {en_rel}")
            self.assertNotEqual(zh_rel, en_rel, key)
            self.assertEqual(doc_path(key, "zh", ROOT), ROOT / zh_rel)
            self.assertEqual(doc_path(key, "en", ROOT), ROOT / en_rel)


class LanguageIsolationTests(unittest.TestCase):
    def test_english_outputs_have_no_cjk(self):
        for name, text in _all_messages("en").items():
            found = CJK.findall(text)
            self.assertFalse(found, f"{name} has CJK {found!r}:\n{text}")
            self.assertTrue(text.strip(), name)
            for phrase in ZH_UI:
                self.assertNotIn(phrase, text, f"{name} leaked Chinese UI: {phrase}")

    def test_chinese_outputs_keep_fixed_wording_and_drop_english_ui(self):
        texts = _all_messages("zh")
        joined = "\n".join(texts.values())
        for phrase in ZH_UI:
            self.assertIn(phrase, joined, f"Chinese wording missing or changed: {phrase}")
        for name, text in texts.items():
            for phrase in EN_UI:
                self.assertNotIn(phrase, text, f"{name} leaked English UI: {phrase}")

    def test_author_email_body_stays_english(self):
        draft = render_author_email(
            "Alex Example",
            "https://www.linkedin.com/in/example-alex",
            to="you@example.com",
        )
        self.assertNotIn("My name is", draft["body"])
        self.assertIn("I am using job seeker", draft["body"])
        self.assertFalse(CJK.search(draft["body"]))
        self.assertFalse(CJK.search(draft["subject"]))

class StarterLayoutTests(unittest.TestCase):
    def test_every_cn_file_has_en_counterpart_and_vice_versa(self):
        cn_files = list(ROOT.rglob("* CN.md")) + list(ROOT.rglob("* CN.yaml"))
        en_files = list(ROOT.rglob("* EN.md")) + list(ROOT.rglob("* EN.yaml"))
        def rel_key(path: Path) -> str:
            rel = path.relative_to(ROOT).as_posix()
            return rel.replace(" CN.", " LANG.").replace(" EN.", " LANG.")
        cn_keys = {rel_key(p) for p in cn_files}
        en_keys = {rel_key(p) for p in en_files}
        self.assertTrue(cn_files, "no CN files found")
        self.assertEqual(cn_keys, en_keys, f"unpaired: cn-only={cn_keys-en_keys} en-only={en_keys-cn_keys}")
        self.assertFalse(list(ROOT.rglob("*.cn.*")), "legacy .cn.* files still exist")
        self.assertFalse(list(ROOT.rglob("*.en.*")), "legacy .en.* files still exist")

    def test_en_files_have_no_cjk(self):
        for path in list(ROOT.rglob("* EN.md")) + list(ROOT.rglob("* EN.yaml")):
            text = path.read_text(encoding="utf-8")
            found = CJK.findall(text)
            self.assertFalse(found, f"{path.relative_to(ROOT)} has CJK {found!r}")

    def test_memory_starters_are_english_only(self):
        self.assertEqual(ENGLISH_ONLY_STARTERS["qa"], "Templates/QA.md")
        self.assertEqual(ENGLISH_ONLY_STARTERS["preferences"], "Templates/Preferences.md")
        for rel in ENGLISH_ONLY_STARTERS.values():
            path = ROOT / rel
            self.assertTrue(path.is_file(), rel)
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.strip(), rel)
            self.assertFalse(CJK.findall(text), f"{rel} has CJK")
            # There must be no cn/en pair for these starters
            stem = path.name.rsplit(".", 1)[0]
            self.assertFalse((path.with_name(stem + ".cn.md")).exists(), f"unexpected pair for {rel}")
            self.assertFalse((path.with_name(stem + ".en.md")).exists(), f"unexpected pair for {rel}")

    def test_root_has_exactly_one_english_readme(self):
        self.assertTrue((ROOT / "README.md").is_file())
        self.assertFalse((ROOT / "README.cn.md").exists())
        self.assertFalse((ROOT / "README.en.md").exists())
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertFalse(CJK.findall(text), "README.md has CJK")

    def test_four_cn_en_pairs_exist(self):
        cn = {p.relative_to(ROOT).as_posix() for p in list(ROOT.rglob("* CN.md")) + list(ROOT.rglob("* CN.yaml"))}
        en = {p.relative_to(ROOT).as_posix() for p in list(ROOT.rglob("* EN.md")) + list(ROOT.rglob("* EN.yaml"))}
        self.assertEqual(
            cn,
            {
                "Guides/Init Script CN.md",
                "Guides/Workflow Script CN.md",
                "Templates/Pending CN.md",
                "Installation and Update CN.md",
            },
        )
        self.assertEqual(
            en,
            {
                "Guides/Init Script EN.md",
                "Guides/Workflow Script EN.md",
                "Templates/Pending EN.md",
                "Installation and Update EN.md",
            },
        )
