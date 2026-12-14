from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from Tests.Support import FIXTURES, ROOT  # noqa: F401

from Lib.Outreach import fill_template, is_hr_or_recruiter, make_draft, should_skip_company


class OutreachTests(unittest.TestCase):
    def test_skip_agency_and_council(self):
        skip, reason = should_skip_company("Bright Staffing Partners")
        self.assertTrue(skip)
        self.assertEqual(reason, "recruitment agency")
        skip, reason = should_skip_company("Example City Council")
        self.assertTrue(skip)
        self.assertEqual(reason, "council")
        skip, reason = should_skip_company("Northbrook Finance Pty Ltd")
        self.assertFalse(skip)

    def test_skip_hr(self):
        self.assertTrue(is_hr_or_recruiter("Talent Acquisition Manager"))
        self.assertTrue(is_hr_or_recruiter("HR Advisor"))
        self.assertFalse(is_hr_or_recruiter("Structural Engineering Lead"))

    def test_fill_and_write_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "outreach - Sam Lee.md"
            make_draft(
                FIXTURES / "Outreach Draft.md",
                output,
                {
                    "name": "Sam Lee",
                    "company": "Northbrook Finance",
                    "job title": "Graduate Accountant",
                    "your name": "Alex Example",
                },
            )
            text = output.read_text(encoding="utf-8")
            self.assertIn("Hello Sam Lee", text)
            self.assertIn("Northbrook Finance is hiring for Graduate Accountant", text)
            self.assertIn("Alex Example", text)
            self.assertNotIn("[", text)


class OutreachSelectionTests(unittest.TestCase):
    def test_select_contacts_drops_hr_and_caps_at_two(self):
        from Lib.OutreachExt import select_contacts

        selected = select_contacts(
            [
                {"name": "Sam Ortiz", "title": "HR Manager", "email": "hr@example.com"},
                {"name": "Jordan Hale", "title": "Director", "email": "jordan.hale@example.com"},
                {"name": "Priya Nair", "title": "Civil Engineering Lead", "linkedin": "https://www.linkedin.com/in/example-priya-nair"},
                {"name": "Lee Chen", "title": "Graduate Engineer"},
            ],
            company_size=80,
            job_title="Junior Engineer",
        )
        names = [item["name"] for item in selected]
        self.assertEqual(names, ["Priya Nair", "Jordan Hale"])
        by_name = {item["name"]: item["channel"] for item in selected}
        self.assertEqual(by_name["Jordan Hale"], "Email")
        self.assertEqual(by_name["Priya Nair"], "LinkedIn")


class OutreachMessageTests(unittest.TestCase):
    def test_contacts_ask_and_confirmation_zh(self):
        from Lib.OutreachExt import format_contacted_confirmation, format_contacts_found

        contacts = [
            {
                "name": "Jordan Hale",
                "title": "Director",
                "email": "jordan.hale@example.com",
                "linkedin": "https://www.linkedin.com/in/example-jordan-hale",
                "channel": "Email",
            },
            {
                "name": "Priya Nair",
                "title": "Civil Engineering Lead",
                "linkedin": "https://www.linkedin.com/in/example-priya-nair",
                "channel": "LinkedIn",
            },
        ]
        text = format_contacts_found(
            "002",
            "Riverbank Projects Pty Ltd",
            contacts,
            "zh",
            website="https://www.example.com/riverbank-projects",
            linkedin="https://www.linkedin.com/company/example-riverbank-projects",
            address="12 Example Street, Richmond VIC 3121",
            business="民用与结构工程设计，面向建筑和河道工程。",
            company_size=80,
        )
        expected = "\n\n".join(
            [
                "002 Riverbank Projects",
                "人数：约 80 人",
                "[官网](https://www.example.com/riverbank-projects)",
                "[LinkedIn](https://www.linkedin.com/company/example-riverbank-projects)",
                "地址：12 Example Street, Richmond",
                "业务：民用与结构工程设计，面向建筑和河道工程。",
                "联系人：",
                "1. Jordan Hale，Director",
                "[LinkedIn](https://www.linkedin.com/in/example-jordan-hale)",
                "[jordan.hale@example.com](mailto:jordan.hale@example.com)",
                "2. Priya Nair，Civil Engineering Lead",
                "[LinkedIn](https://www.linkedin.com/in/example-priya-nair)",
                "请告诉我：联系谁，用 LinkedIn 还是邮箱。",
            ]
        )
        self.assertEqual(text, expected)
        confirmation = format_contacted_confirmation(
            "002",
            "Riverbank Projects Pty Ltd",
            contacts,
            "2026-11-19",
            "zh",
        )
        self.assertEqual(
            confirmation,
            "\n\n".join(
                [
                    "002 Riverbank Projects 已记为已联系。",
                    "进度表状态：Contacted。",
                    "联系日期：2026-11-19。",
                    "联系人：",
                    "1. Jordan Hale（Director），Email",
                    "2. Priya Nair（Civil Engineering Lead），LinkedIn",
                ]
            ),
        )



    def test_short_address_and_prepared_message(self):
        from Lib.OutreachExt import first_name, format_outreach_actions, prepare_outreach_message, short_address

        self.assertEqual(short_address("12 Example Street, Richmond VIC 3121"), "12 Example Street, Richmond")
        self.assertEqual(short_address("12 Example Street, Richmond, Victoria 3121"), "12 Example Street, Richmond")
        self.assertEqual(first_name("Jordan Hale"), "Jordan")
        body = (
            "Subject: Following up on my application for Junior Engineer\n\n"
            "Hi Jordan Hale,\n\n"
            "I recently applied for the Junior Engineer position at your company, "
            "and I am writing to you as Director.\n\nKind regards,\nAlex Example\n"
        )
        email = prepare_outreach_message(body, "Email", "Jordan Hale")
        linkedin = prepare_outreach_message(body, "LinkedIn", "Jordan Hale")
        self.assertTrue(email.startswith("Subject:"))
        self.assertIn("Hi Jordan,", email)
        self.assertNotIn("I am writing to you as", email)
        self.assertFalse(linkedin.startswith("Subject:"))
        self.assertIn("Hi Jordan,", linkedin)
        connect = format_outreach_actions(
            "002",
            "Riverbank Projects Pty Ltd",
            [{"name": "Priya Nair", "channel": "LinkedIn", "text": "Hi Priya,"}],
            "zh",
            inmail_mode="connect",
        )
        self.assertIn("没有 InMail，我会先向对方发送好友申请。对方通过后告诉我，我再发这条消息。", connect)
        self.assertNotIn("如下", connect)
        self.assertNotIn("请打开核对", connect)
        self.assertNotIn("Hi Priya", connect)
        self.assertNotIn("-----", connect)



    def test_rank_ad_contact_and_large_company(self):
        from Lib.OutreachExt import rank_contacts, suggested_channel

        self.assertEqual(suggested_channel({"linkedin": "https://example.com/in/x"}), "LinkedIn")
        selected, backups = rank_contacts(
            [
                {"name": "Sam Ortiz", "title": "Talent Partner", "email": "hr@example.com"},
                {"name": "Jordan Hale", "title": "Director", "linkedin": "https://example.com/in/j"},
                {"name": "Priya Nair", "title": "Civil Engineering Lead", "linkedin": "https://example.com/in/p"},
                {"name": "Alex Kim", "title": "Project Coordinator", "named_in_ad": "yes", "linkedin": "https://example.com/in/a"},
            ],
            company_size=80,
            job_title="Junior Engineer",
            discipline="civil",
        )
        self.assertEqual([item["name"] for item in selected], ["Alex Kim", "Priya Nair"])
        self.assertEqual([item["name"] for item in backups], ["Jordan Hale"])
        large, _ = rank_contacts(
            [
                {"name": "Jordan Hale", "title": "Director", "linkedin": "https://example.com/in/j"},
                {"name": "Priya Nair", "title": "Civil Engineering Lead", "linkedin": "https://example.com/in/p"},
            ],
            company_size=1500,
            job_title="Junior Engineer",
            discipline="civil",
        )
        self.assertEqual([item["name"] for item in large], ["Priya Nair"])
        local, _ = rank_contacts(
            [
                {"name": "Jordan Hale", "title": "Director", "linkedin": "https://example.com/in/j", "location": "Melbourne, Victoria"},
                {"name": "Priya Nair", "title": "Civil Engineering Lead", "linkedin": "https://example.com/in/p", "location": "Melbourne, Victoria"},
            ],
            company_size=80,
            job_title="Junior Engineer",
            discipline="civil",
            cities=["Melbourne"],
            states=["Victoria", "VIC"],
        )
        self.assertEqual([item["name"] for item in local], ["Priya Nair", "Jordan Hale"])

    def test_not_found_message(self):
        from Lib.OutreachExt import format_contacts_found

        self.assertEqual(
            format_contacts_found("002", "Riverbank Projects Pty Ltd", [], "zh"),
            "没找到。\n\n按规则不会转去联系 HR 或招聘人员。",
        )



    def test_author_email_draft(self):
        from Lib.OutreachExt import (
            format_author_draft_saved,
            format_author_email_draft,
            render_author_email,
        )

        draft = render_author_email(
            "Alex Example",
            "https://www.linkedin.com/in/example-alex",
            to="you@example.com",
        )
        self.assertEqual(draft["to"], "you@example.com")
        self.assertEqual(draft["subject"], "LinkedIn Sales Navigator trial for job seeker")
        self.assertIn("I am using job seeker", draft["body"])
        self.assertIn("2-month LinkedIn Sales Navigator free trial", draft["body"])
        self.assertIn("50 InMails per month", draft["body"])
        self.assertNotIn("My name is Alex Example", draft["body"])
        self.assertTrue(draft["body"].lstrip().startswith("Hello,"))
        self.assertIn("I am using job seeker and would like", draft["body"])
        self.assertIn("Kind regards,\nAlex Example", draft["body"])
        self.assertIn("https://www.linkedin.com/in/example-alex", draft["body"])
        rendered = format_author_email_draft(draft)
        self.assertIn("To: you@example.com", rendered)
        self.assertIn("Subject: LinkedIn Sales Navigator trial for job seeker", rendered)
        self.assertEqual(
            format_author_draft_saved("zh"),
            "给作者的邮件我已存进你的邮箱草稿箱，不会发送。你决定是否发送。邮件里附了你的 LinkedIn 主页，因为作者需要先加你为好友，再通过好友分享 LinkedIn Sales Navigator 的试用。",
        )



    def test_format_replies_and_connection_accepted(self):
        from Lib.OutreachExt import format_replies_found

        interview = "Thanks for getting in touch. We would like to invite you to an interview next week. Please let me know your availability."
        decline = "Thank you for your message. I'm afraid we will not be moving forward, but I wish you all the best."
        both = format_replies_found(
            "002",
            "Riverbank Projects Pty Ltd",
            [
                {"name": "Jordan Hale", "channel": "Email", "text": interview},
                {"name": "Priya Nair", "channel": "LinkedIn", "text": decline},
            ],
            "zh",
            reply_date="2026-11-19",
        )
        self.assertEqual(
            both,
            "\n\n".join(
                [
                    "002 Riverbank Projects",
                    "Jordan Hale 11月19日回复了邮件：",
                    interview,
                    "Priya Nair 11月19日回复了 LinkedIn 私信：",
                    decline,
                    "已更新进度表 Excel。",
                ]
            ),
        )
        self.assertEqual(
            format_replies_found(
                "002",
                "Riverbank Projects Pty Ltd",
                [{"name": "Jordan Hale", "channel": "Email", "text": interview}],
                "zh",
                reply_date="2026-11-19",
            ),
            "\n\n".join(
                [
                    "002 Riverbank Projects",
                    "Jordan Hale 11月19日回复了邮件：",
                    interview,
                    "已更新进度表 Excel。",
                ]
            ),
        )
        self.assertEqual(
            format_replies_found(
                "002",
                "Riverbank Projects Pty Ltd",
                [{"name": "Priya Nair", "channel": "LinkedIn", "text": decline}],
                "zh",
                reply_date="2026-11-19",
            ),
            "\n\n".join(
                [
                    "002 Riverbank Projects",
                    "Priya Nair 11月19日回复了 LinkedIn 私信：",
                    decline,
                    "已更新进度表 Excel。",
                ]
            ),
        )
        self.assertEqual(
            format_replies_found("001", "Example Engineering Pty Ltd", [], "zh"),
            "",
        )
        self.assertEqual(
            format_replies_found(
                "005",
                "Harbour Civil Pty Ltd",
                [{"name": "Chris Rowe", "channel": "LinkedIn", "kind": "accepted"}],
                "zh",
            ),
            "\n\n".join(
                [
                    "005 Harbour Civil",
                    "Chris Rowe 已通过 LinkedIn 好友申请。我现在用浏览器打开 LinkedIn 发给对方。",
                ]
            ),
        )


class OutreachPipelineTests(unittest.TestCase):
    def test_scripts_filter_draft_and_mark_contacted(self):
        import importlib.util
        import io
        from contextlib import redirect_stdout

        from Tests.Support import copy_tracker
        from Lib.Paths import job_folder
        from Lib.Tracker import add_row, load_rows

        def load(name: str, path: Path):
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)
            return module

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tracker = copy_tracker(root / "Data")
            job_no = add_row(
                tracker,
                {
                    "Job No.": "002",
                    "Company": "Riverbank Projects Pty Ltd",
                    "Job Title": "Junior Engineer",
                    "Platform": "LinkedIn",
                    "Application Method": "Platform",
                    "Status": "Applied",
                },
            )
            profile = root / "Profile"
            profile.mkdir(parents=True)
            (profile / "Outreach Draft.md").write_text(
                (FIXTURES / "Outreach Draft.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (root / "Config").mkdir(parents=True, exist_ok=True)
            (root / "Config" / "Config.yaml").write_text(
                "language: zh\noutreach_enabled: true\nlinkedin_inmail: self\nauthor_email: you@example.com\n",
                encoding="utf-8",
            )
            present = load("present_contacts_cli", ROOT / "Skills" / "5 Outreach" / "Scripts" / "PresentContacts.py")
            draft = load("make_draft_cli", ROOT / "Skills" / "5 Outreach" / "Scripts" / "MakeDraft.py")
            confirm = load("confirm_contacted_cli", ROOT / "Skills" / "5 Outreach" / "Scripts" / "ConfirmContacted.py")
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = present.main(
                    [
                        "--job-no",
                        job_no,
                        "--root",
                        str(root),
                        "--language",
                        "zh",
                        "--size",
                        "80",
                        "--website",
                        "https://www.example.com/riverbank-projects",
                        "--linkedin",
                        "https://www.linkedin.com/company/example-riverbank-projects",
                        "--address",
                        "12 Example Street, Richmond VIC 3121",
                        "--business",
                        "民用与结构工程设计，面向建筑和河道工程。",
                        "--contact",
                        "name=Sam Ortiz|title=HR Manager|email=hr@example.com",
                        "--contact",
                        "name=Jordan Hale|title=Director|location=Melbourne, Victoria|email=jordan.hale@example.com|linkedin=https://www.linkedin.com/in/example-jordan-hale",
                        "--contact",
                        "name=Priya Nair|title=Civil Engineering Lead|location=Melbourne, Victoria|linkedin=https://www.linkedin.com/in/example-priya-nair",
                    ]
                )
            self.assertEqual(code, 0, buf.getvalue())
            ask = buf.getvalue().strip()
            self.assertIn("Jordan Hale", ask)
            self.assertIn("Priya Nair", ask)
            self.assertNotIn("Sam Ortiz", ask)
            self.assertIn(f"{job_no} Riverbank Projects", ask)
            self.assertLess(ask.find(f"{job_no} Riverbank Projects"), ask.find("人数："))
            self.assertNotIn("可以外联的人如下", ask)
            self.assertIn("[官网](https://www.example.com/riverbank-projects)", ask)
            self.assertNotIn("官网：", ask)
            self.assertIn("请告诉我：联系谁，用 LinkedIn 还是邮箱。", ask)
            self.assertIn("地址：12 Example Street, Richmond", ask)
            self.assertNotIn("VIC", ask)
            self.assertIn("业务：", ask)
            self.assertNotIn("主营", ask)
            self.assertNotIn("公司：", ask)
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(str(rows[job_no]["Address"]), "12 Example Street, Richmond")
            self.assertEqual(rows[job_no]["Company Size"], "50~200")
            self.assertFalse(rows[job_no].get("Contact 1 Website"))
            from openpyxl import load_workbook
            from Lib.Paths import tracker_path
            wb = load_workbook(tracker_path(root))
            ws = wb.active
            website = None
            for row in ws.iter_rows(min_row=3, max_col=16):
                if str(row[0].value) == job_no:
                    website = row[11]  # company Website (35-col layout: L = index 11)
                    break
            wb.close()
            self.assertIsNotNone(website)
            self.assertIsNotNone(website.hyperlink)
            self.assertEqual(website.hyperlink.target, "https://www.example.com/riverbank-projects")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = draft.main(
                    [
                        "--job-no",
                        job_no,
                        "--root",
                        str(root),
                        "--language",
                        "zh",
                        "--your-name",
                        "Alex Example",
                        "--contact",
                        "name=Jordan Hale|title=Director|channel=Email|email=jordan.hale@example.com|linkedin=https://www.linkedin.com/in/example-jordan-hale",
                        "--contact",
                        "name=Priya Nair|title=Civil Engineering Lead|channel=LinkedIn|linkedin=https://www.linkedin.com/in/example-priya-nair",
                    ]
                )
            self.assertEqual(code, 0, buf.getvalue())
            preview = buf.getvalue().strip()
            self.assertEqual(
                preview,
                "\n\n".join(
                    [
                        f"{job_no} Riverbank Projects 给 Jordan Hale 的邮件我会存进你的邮箱草稿箱，不会发送。你发送后告诉我。",
                        f"{job_no} Riverbank Projects 给 Priya Nair 的 LinkedIn 私信我现在用浏览器打开 LinkedIn 发给对方。",
                    ]
                ),
            )
            self.assertNotIn("如下", preview)
            self.assertNotIn("Hello", preview)
            self.assertNotIn("Subject:", preview)
            self.assertNotIn("-----", preview)
            from Lib.Paths import outreach_folder
            folder = outreach_folder(root, job_no, "Riverbank Projects Pty Ltd")
            self.assertTrue((folder / "Outreach - Riverbank Projects - Jordan Hale.md").is_file())
            self.assertTrue((folder / "Outreach - Riverbank Projects - Priya Nair.md").is_file())
            self.assertTrue(folder.as_posix().endswith(f"Data/Outreach/{job_no} Riverbank Projects"))
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows[job_no]["Status"], "Outreach Drafted")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = confirm.main(
                    [
                        "--job-no",
                        job_no,
                        "--root",
                        str(root),
                        "--language",
                        "zh",
                        "--date",
                        "2026-11-19",
                        "--contact",
                        "name=Jordan Hale|title=Director|channel=Email|email=jordan.hale@example.com",
                        "--contact",
                        "name=Priya Nair|title=Civil Engineering Lead|channel=LinkedIn|linkedin=https://www.linkedin.com/in/example-priya-nair",
                    ]
                )
            self.assertEqual(code, 0, buf.getvalue())
            self.assertIn("已记为已联系。", buf.getvalue())
            self.assertIn("进度表状态：Contacted。", buf.getvalue())
            self.assertNotIn("Contacted：Yes", buf.getvalue())
            self.assertNotIn("联系方式：", buf.getvalue())
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows[job_no]["Status"], "Contacted")
            self.assertEqual(str(rows[job_no]["Contacted"]), "Yes")
            self.assertEqual(str(rows[job_no]["Contact 1"]), "Jordan Hale")
            self.assertEqual(str(rows[job_no]["Contact 1 Title"]), "Director")
            self.assertEqual(str(rows[job_no]["Contact 1 Contact Date"]), "2026-11-19")
            self.assertEqual(str(rows[job_no]["Contact 1 Contact Method"]), "Email")
            self.assertEqual(str(rows[job_no]["Contact 2"]), "Priya Nair")
            self.assertEqual(str(rows[job_no]["Contact 2 Contact Method"]), "LinkedIn")



    def test_record_replies_updates_tracker_and_is_silent_when_empty(self):
        import importlib.util
        import io
        from contextlib import redirect_stdout

        from Tests.Support import copy_tracker
        from Lib.Tracker import add_row, load_rows, set_status

        def load(name: str, path: Path):
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)
            return module

        interview = (
            "Thanks for getting in touch. We would like to invite you to an interview next week. "
            "Please let me know your availability."
        )
        decline = (
            "Thank you for your message. I'm afraid we will not be moving forward, "
            "but I wish you all the best."
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tracker = copy_tracker(root / "Data")
            job_no = add_row(
                tracker,
                {
                    "Job No.": "002",
                    "Company": "Riverbank Projects Pty Ltd",
                    "Job Title": "Junior Engineer",
                    "Platform": "LinkedIn",
                    "Application Method": "Platform",
                    "Status": "Contacted",
                    "Contact 1": "Jordan Hale",
                    "Contact 1 Title": "Director",
                    "Contact 1 Email": "jordan.hale@example.com",
                    "Contact 1 Contact Method": "Email",
                    "Contact 2": "Priya Nair",
                    "Contact 2 Title": "Civil Engineering Lead",
                    "Contact 2 Contact Method": "LinkedIn",
                },
            )
            silent_no = add_row(
                tracker,
                {
                    "Company": "Example Engineering Pty Ltd",
                    "Job Title": "Graduate Engineer",
                    "Platform": "SEEK",
                    "Application Method": "Platform",
                    "Status": "Contacted",
                    "Contact 1": "Alex Example",
                    "Contact 1 Title": "Principal Engineer",
                    "Contact 1 Contact Method": "Email",
                },
            )
            accepted_no = add_row(
                tracker,
                {
                    "Company": "Harbour Civil Pty Ltd",
                    "Job Title": "Junior Engineer",
                    "Platform": "LinkedIn",
                    "Application Method": "Platform",
                    "Status": "Outreach Drafted",
                    "Contact 1": "Chris Rowe",
                    "Contact 1 Title": "Engineering Manager",
                    "Contact 1 LinkedIn": "https://www.linkedin.com/in/example-chris-rowe",
                    "Contact 1 Contact Method": "LinkedIn",
                },
            )
            (root / "Config").mkdir(parents=True, exist_ok=True)
            (root / "Config" / "Config.yaml").write_text(
                "language: zh\noutreach_enabled: true\n",
                encoding="utf-8",
            )
            record = load(
                "record_replies_cli",
                ROOT / "Skills" / "5 Outreach" / "Scripts" / "RecordReplies.py",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = record.main(
                    [
                        "--job-no",
                        job_no,
                        "--root",
                        str(root),
                        "--language",
                        "zh",
                        "--date",
                        "2026-11-19",
                        "--reply",
                        f"name=Jordan Hale|channel=Email|text={interview}",
                        "--reply",
                        f"name=Priya Nair|channel=LinkedIn|text={decline}",
                    ]
                )
            self.assertEqual(code, 0, buf.getvalue())
            self.assertIn("Jordan Hale 11月19日回复了邮件：", buf.getvalue())
            self.assertIn(interview, buf.getvalue())
            self.assertIn("Priya Nair 11月19日回复了 LinkedIn 私信：", buf.getvalue())
            self.assertIn("已更新进度表 Excel。", buf.getvalue())
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows[job_no]["Status"], "Replied")
            self.assertEqual(str(rows[job_no]["Replied"]), "Yes")
            self.assertEqual(str(rows[job_no]["Contact 1 Replied"]), "Yes")
            self.assertEqual(str(rows[job_no]["Contact 1 Reply Date"]), "2026-11-19")
            self.assertEqual(str(rows[job_no]["Contact 2 Replied"]), "Yes")
            self.assertEqual(str(rows[job_no]["Contact 2 Reply Date"]), "2026-11-19")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = record.main(
                    ["--job-no", silent_no, "--root", str(root), "--language", "zh"]
                )
            self.assertEqual(code, 0, buf.getvalue())
            self.assertEqual(buf.getvalue(), "")
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows[silent_no]["Status"], "Contacted")
            self.assertEqual(str(rows[silent_no]["Replied"]), "No")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = record.main(
                    [
                        "--job-no",
                        accepted_no,
                        "--root",
                        str(root),
                        "--language",
                        "zh",
                        "--reply",
                        "name=Chris Rowe|channel=LinkedIn|kind=accepted",
                    ]
                )
            self.assertEqual(code, 0, buf.getvalue())
            self.assertEqual(
                buf.getvalue().strip(),
                f"{accepted_no} Harbour Civil\n\nChris Rowe 已通过 LinkedIn 好友申请。我现在用浏览器打开 LinkedIn 发给对方。",
            )
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows[accepted_no]["Status"], "Outreach Drafted")
            self.assertNotEqual(str(rows[accepted_no].get("Replied") or "No"), "Yes")


class DocumentNamingTests(unittest.TestCase):
    def test_helpers_use_canonical_names_and_never_create_old_folders(self):
        from Lib.Docs import default_output_paths
        from Lib.Paths import (
            backups_dir,
            cover_letter_dir,
            data_dir,
            document_filename,
            job_folder,
            jobs_dir,
            logs_dir,
            outreach_dir,
            outreach_folder,
            profile_dir,
            raw_dir,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy_job = root / "data" / "cover-letter" / "002-Riverbank-Projects"
            legacy_job.mkdir(parents=True)
            legacy_pdf = legacy_job / "cover-letter-Riverbank-Projects.pdf"
            legacy_pdf.write_bytes(b"%PDF-1.4")
            (root / "Skills").mkdir()
            (root / "Config").mkdir()
            (root / "README.md").write_text("readme", encoding="utf-8")

            folder = cover_letter_dir(root)
            self.assertEqual(folder.parent.name, "Data")
            self.assertEqual(folder.name, "Cover Letter")
            self.assertNotIn("data", {p.name for p in root.iterdir()})
            self.assertNotIn("cover-letter", {p.name for p in (root / "Data").iterdir()})
            job = job_folder(root, "002", "Riverbank Projects Pty Ltd")
            self.assertTrue(job.as_posix().endswith("Data/Cover Letter/002 Riverbank Projects"))
            self.assertTrue((job / "Cover Letter - Riverbank Projects.pdf").is_file())
            self.assertFalse((job / "cover-letter-Riverbank-Projects.pdf").exists())
            self.assertFalse(any(child.name == "002-Riverbank-Projects" for child in folder.iterdir()))
            self.assertEqual(
                document_filename("Cover Letter", "Riverbank Projects Pty Ltd", "pdf"),
                "Cover Letter - Riverbank Projects.pdf",
            )
            self.assertEqual(
                document_filename("Application email", "Riverbank Projects Pty Ltd", "md"),
                "Application Email - Riverbank Projects.md",
            )
            self.assertEqual(
                document_filename("cv", "Riverbank Projects Pty Ltd", "pdf"),
                "CV - Riverbank Projects.pdf",
            )
            paths = default_output_paths(job, "Riverbank Projects Pty Ltd")
            self.assertEqual(paths["pdf"].name, "Cover Letter - Riverbank Projects.pdf")
            self.assertEqual(paths["email"].name, "Application Email - Riverbank Projects.md")
            outreach = outreach_folder(root, "002", "Riverbank Projects Pty Ltd")
            self.assertTrue(outreach.as_posix().endswith("Data/Outreach/002 Riverbank Projects"))

            created = [
                data_dir(root),
                profile_dir(root),
                jobs_dir(root),
                raw_dir(root),
                logs_dir(root),
                backups_dir(root),
                outreach_dir(root),
                cover_letter_dir(root),
            ]
            for path in created:
                path.mkdir(parents=True, exist_ok=True)
            found = {item.name for item in root.rglob("*") if item.is_dir()}
            for old in ("data", "cover-letter", "jobs", "raw", "logs", "outreach", "profile", "skills", "config"):
                self.assertNotIn(old, found)
            self.assertIn("Data", found)
            self.assertIn("Cover Letter", found)
            self.assertIn("Outreach", found)
            self.assertIn("Jobs", found)


if __name__ == "__main__":
    unittest.main()
