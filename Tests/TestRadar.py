from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from Tests.Support import FIXTURES, copy_tracker

from Lib.Filters import parse_job_filters
from Lib.Radar import (
    CAT_ALREADY_APPLIED,
    CAT_ALREADY_REJECTED,
    CAT_HARD_NO,
    CAT_REVIEW,
    VerificationError,
    detect_platform,
    JobAd,
    dedupe,
    parse_all,
    run_radar,
    scan_directory,
    scan_email,
    verify_counts,
    write_log,
)
from Lib.Tracker import add_row, set_status


class ScanAndParseTests(unittest.TestCase):
    def test_scan_eml_detects_seek(self):
        path = FIXTURES / "EML" / "Seek Alert.eml"
        item = scan_email(path)
        self.assertEqual(item.platform, "SEEK")
        self.assertIn("seek-test-9001", item.message_id)
        self.assertTrue(item.body_html)

    def test_detect_platform_from_sender(self):
        self.assertEqual(detect_platform("jobalerts@linkedin.com"), "LinkedIn")
        self.assertEqual(detect_platform("no-reply@indeedemail.com"), "Indeed")

    def test_parse_each_platform(self):
        emails = scan_directory(FIXTURES / "Raw")
        self.assertEqual(len(emails), 3)
        jobs = parse_all(emails)
        by_id = {job.job_id: job for job in jobs}
        # SEEK table rows, including the duplicate 90000001.
        self.assertEqual(by_id["90000001"].title, "Graduate Accountant")
        self.assertEqual(by_id["90000001"].company, "Northbrook Finance Pty Ltd")
        self.assertIn("Melbourne", by_id["90000001"].location)
        self.assertEqual(by_id["90000001"].platform, "SEEK")
        self.assertEqual(by_id["90000002"].company, "Harbour Ledger Pty Ltd")
        self.assertIn("Sydney", by_id["90000002"].location)
        # LinkedIn structured blocks.
        self.assertEqual(by_id["90000011"].company, "Example State University")
        self.assertEqual(by_id["90000011"].platform, "LinkedIn")
        # Indeed jk= ids.
        self.assertEqual(by_id["abc111def222"].title, "Site-Based Technician")
        self.assertEqual(by_id["abc111def222"].platform, "Indeed")
        ids = [job.job_id for job in jobs]
        self.assertEqual(ids.count("90000001"), 1, "same-file duplicate links are collapsed while parsing")


class RadarPipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.tracker = copy_tracker(self.root)
        add_row(
            self.tracker,
            {
                "Job No.": "002",
                "Company": "Already Applied Demo Co",
                "Job Title": "Junior Engineer",
                "Platform": "SEEK",
            },
        )
        set_status(self.tracker, "002", {"Status": "Applied"})
        add_row(
            self.tracker,
            {
                "Job No.": "003",
                "Company": "Rejected Demo Co",
                "Job Title": "Junior Engineer",
                "Platform": "SEEK",
            },
        )
        set_status(self.tracker, "003", {"Status": "Rejected"})
        self.filters = FIXTURES / "Job Filters.md"
        self.raw = FIXTURES / "Raw"

    def tearDown(self):
        self.tmp.cleanup()

    def test_full_pipeline_categories_and_counts(self):
        payload = run_radar(self.raw, self.tracker, self.filters, logs_dir=self.root / "Logs")
        counts = payload["counts"]
        jobs = payload["jobs"]
        self.assertEqual(payload["email_count"], 3)
        # 4 SEEK unique + 2 LinkedIn + 2 Indeed = 8 extracted (same-file duplicate already collapsed).
        self.assertEqual(payload["extracted_count"], 8)
        self.assertEqual(counts["unique"], 8)
        self.assertEqual(counts[CAT_ALREADY_APPLIED], 1)
        self.assertEqual(counts[CAT_ALREADY_REJECTED], 1)
        self.assertEqual(counts[CAT_HARD_NO], 4)
        self.assertEqual(counts[CAT_REVIEW], 2)
        self.assertEqual(
            counts[CAT_ALREADY_APPLIED]
            + counts[CAT_ALREADY_REJECTED]
            + counts[CAT_HARD_NO]
            + counts[CAT_REVIEW],
            counts["unique"],
        )

        by_id = {job["job_id"]: job for job in jobs}
        self.assertEqual(by_id["90000001"]["category"], CAT_REVIEW)
        self.assertTrue(by_id["90000001"]["shown"])
        self.assertEqual(by_id["90000002"]["category"], CAT_HARD_NO)
        self.assertEqual(by_id["90000002"]["rule_id"], "location")
        self.assertEqual(by_id["90000003"]["category"], CAT_ALREADY_APPLIED)
        self.assertEqual(by_id["90000004"]["category"], CAT_ALREADY_REJECTED)
        self.assertEqual(by_id["90000011"]["category"], CAT_HARD_NO)
        self.assertEqual(by_id["90000011"]["rule_id"], "university")
        self.assertEqual(by_id["90000012"]["category"], CAT_REVIEW)
        self.assertEqual(by_id["abc111def222"]["category"], CAT_HARD_NO)
        self.assertEqual(by_id["abc111def222"]["rule_id"], "site_work")
        self.assertEqual(by_id["abc333def444"]["category"], CAT_HARD_NO)
        self.assertEqual(by_id["abc333def444"]["rule_id"], "pr_or_citizenship")

        listing = payload["review_list"]
        self.assertIn("Northbrook Finance", listing)
        self.assertIn("Riverbank Projects", listing)
        self.assertIn("以下是完全符合要求的：", listing)
        self.assertIn("[01. ", listing)
        self.assertIn("https://www.seek.com.au/job/", listing)
        self.assertIn("https://www.linkedin.com/jobs/view/", listing)
        self.assertNotIn("备注：", listing)
        self.assertNotIn("Harbour Ledger", listing)
        self.assertNotIn("Example State University", listing)
        self.assertIn("完全符合：", payload["summary"])
        self.assertIn("不符合：", payload["summary"])

        # verify_counts agrees, and a broken total fails.
        from Lib.Radar import JobAd

        unique = [JobAd(**{k: v for k, v in item.items() if k in JobAd.__dataclass_fields__}) for item in jobs]
        verify_counts(3, 8, unique, expected_emails=3, expected_extracted=8)
        unique[0].category = "nope"
        with self.assertRaises(VerificationError):
            verify_counts(3, 8, unique)

    def test_filter_rules_parse(self):
        rules = parse_job_filters(self.filters)
        self.assertIn("Melbourne", rules.target_locations)
        self.assertTrue(rules.reject_pr_required)
        self.assertTrue(rules.reject_university)
        self.assertTrue(rules.reject_site_work)



class DedupeTests(unittest.TestCase):
    def test_same_job_id_and_normalised_company_title(self):
        first = JobAd(
            title="Graduate Accountant",
            company="Northbrook Finance Pty Ltd",
            location="Melbourne VIC",
            link="https://www.seek.com.au/job/90000001",
            platform="SEEK",
            email_id="a",
            job_id="90000001",
        )
        second = JobAd(
            title="Graduate Accountant",
            company="Northbrook Finance",
            location="Melbourne VIC",
            link="https://www.seek.com.au/job/90000001?tracking=1",
            platform="SEEK",
            email_id="b",
            job_id="90000001",
        )
        unique, duplicates = dedupe([first, second])
        self.assertEqual(len(unique), 1)
        self.assertEqual(len(duplicates), 1)




class LanguageAndRoleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.tracker = copy_tracker(self.root)
        add_row(
            self.tracker,
            {"Job No.": "002", "Company": "Already Applied Demo Co", "Job Title": "Junior Engineer", "Platform": "SEEK"},
        )
        set_status(self.tracker, "002", {"Status": "Applied"})
        add_row(
            self.tracker,
            {"Job No.": "003", "Company": "Rejected Demo Co", "Job Title": "Junior Engineer", "Platform": "SEEK"},
        )
        set_status(self.tracker, "003", {"Status": "Rejected"})
        self.filters = FIXTURES / "Job Filters.md"
        self.raw = FIXTURES / "Raw"

    def tearDown(self):
        self.tmp.cleanup()

    def test_log_follows_language(self):
        logs = self.root / "Logs"
        payload = run_radar(
            self.raw, self.tracker, self.filters, logs_dir=logs, language="zh"
        )
        write_log(payload, logs, "demo")
        md = (logs / "Radar demo.md").read_text(encoding="utf-8")
        self.assertIn("雷达记录", md)
        self.assertIn("完全符合：", md)
        self.assertIn("不符合：", md)
        self.assertIn("拿来讨论的岗位", md)
        self.assertNotIn("Exact match:", md)

        logs_en = self.root / "logs-en"
        payload_en = run_radar(
            self.raw, self.tracker, self.filters, logs_dir=logs_en, language="en"
        )
        write_log(payload_en, logs_en, "demo-en")
        md_en = (logs_en / "Radar demo-en.md").read_text(encoding="utf-8")
        self.assertIn("Exact match:", md_en)
        self.assertIn("Jobs to discuss", md_en)
        self.assertIn("Applied/Skipped:", md_en)
        self.assertNotIn("完全符合：", md_en)

    def test_target_roles_mismatch_and_partial(self):
        roles = ["Senior Building Engineer", "Senior Bridge Engineer"]
        payload = run_radar(
            self.raw,
            self.tracker,
            self.filters,
            logs_dir=self.root / "Logs",
            language="zh",
            target_roles=roles,
        )
        by_id = {job["job_id"]: job for job in payload["jobs"]}
        # Accountant is unrelated.
        self.assertEqual(by_id["90000001"]["category"], CAT_HARD_NO)
        self.assertEqual(by_id["90000001"]["rule_id"], "role_mismatch")
        # Junior Engineer shares "Engineer" but not seniority / building / bridge.
        self.assertEqual(by_id["90000012"]["category"], CAT_REVIEW)
        self.assertEqual(by_id["90000012"]["rule_id"], "role_partial")
        self.assertTrue(by_id["90000012"]["note"])
        # Location / PR / university / site still win when they also apply.
        self.assertEqual(by_id["90000002"]["rule_id"], "location")
        self.assertEqual(by_id["abc333def444"]["rule_id"], "pr_or_citizenship")
        listing = payload["review_list"]
        self.assertIn("Riverbank Projects", listing)
        self.assertNotIn("Northbrook Finance", listing)
        self.assertNotIn("备注：", listing)
        self.assertIn("以下是模棱两可的：", listing)
        self.assertIn("https://www.linkedin.com/jobs/view/90000012)（", listing)
        self.assertIn("模棱两可：1", payload["summary"])


class RenderDiscussTests(unittest.TestCase):
    def test_render_requires_short_single_line_summaries(self):
        from Lib.Radar import RenderError, format_review_list, is_summary_valid, render_discuss, write_discuss_file

        ok, _ = is_summary_valid("墨尔本的工程设计公司，做桥梁和建筑。")
        self.assertTrue(ok)
        bad, why = is_summary_valid("")
        self.assertFalse(bad)
        self.assertEqual(why, "missing")
        long_zh = "这是一句超过四十个汉字用来测试摘要长度限制的话并且还要再加一些字让它更长才会失败对吧再补几个字。"
        self.assertGreater(len(long_zh.replace(" ", "")), 44)
        ok, why = is_summary_valid(long_zh)
        self.assertFalse(ok)

        jobs = [
            {
                "title": "Junior Engineer",
                "company": "Riverbank Projects Pty Ltd",
                "location": "Melbourne VIC",
                "platform": "LinkedIn",
                "link": "https://www.linkedin.com/jobs/view/90000012",
                "category": "review",
                "shown": True,
                "company_summary": "",
                "role_summary": "",
                "job_id": "90000012",
            }
        ]
        with self.assertRaises(RenderError):
            format_review_list(jobs, "zh", require_summaries=True)

        jobs[0]["company_summary"] = "墨尔本工程项目公司。"
        jobs[0]["role_summary"] = "初级工程师，职责未在广告中写明。"
        text = format_review_list(jobs, "zh", require_summaries=True)
        expected_zh = "\n".join(
            [
                "以下是完全符合要求的：",
                "[01. Riverbank Projects Pty Ltd, Junior Engineer, Melbourne VIC](https://www.linkedin.com/jobs/view/90000012)",
                "公司：墨尔本工程项目公司。",
                "岗位：初级工程师，职责未在广告中写明。",
                "",
                "以下是模棱两可的：",
                "无",
                "",
                "投哪几个？",
            ]
        )
        self.assertEqual(text, expected_zh)
        self.assertNotIn("备注", text)
        english = format_review_list(jobs, "en", require_summaries=True)
        expected_en = "\n".join(
            [
                "Exact matches:",
                "[01. Riverbank Projects Pty Ltd, Junior Engineer, Melbourne VIC](https://www.linkedin.com/jobs/view/90000012)",
                "Company: 墨尔本工程项目公司。",
                "Role: 初级工程师，职责未在广告中写明。",
                "",
                "Borderline matches:",
                "None",
                "",
                "Which ones would you like to apply for?",
            ]
        )
        self.assertEqual(english, expected_en)
        self.assertNotIn("Note:", english)

        jobs[0]["role_summary"] = "line one" + chr(10) + "line two"
        with self.assertRaises(RenderError):
            format_review_list(jobs, "zh", require_summaries=True)

    def test_outlook_safelink_unwrapping_and_plain_text_fallback(self):
        from Lib.Radar import EmailFile, _clean_url, parse_jobs

        wrapped = (
            "https://aus01.safelinks.protection.outlook.com/?url="
            "https%3A%2F%2Fwww.seek.com.au%2Fjob%2F96355718&data=05%7C02"
        )
        self.assertEqual(_clean_url(wrapped), "https://www.seek.com.au/job/96355718")

        ef = EmailFile(
            path="outlook.txt",
            platform="SEEK",
            message_id="m1",
            subject="SEEK Job Alert",
            sender="alert@seek.com.au",
            date="2026-12-10",
            body_html="",
            body_text="Dimpat Constructions - Melbourne VIC\nEstimator\n<" + wrapped + ">\n",
        )
        parsed = parse_jobs(ef)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].company, "Dimpat Constructions")
        self.assertEqual(parsed[0].title, "Estimator")
        self.assertEqual(parsed[0].link, "https://www.seek.com.au/job/96355718")

    def test_outlook_markdown_cards_and_sendgrid_links(self):
        from Lib.Radar import EmailFile, parse_jobs

        wrapped_job1 = (
            "https://jpn01.safelinks.protection.outlook.com/?url="
            "https%3A%2F%2Femail.s.seek.com.au%2Funi%2Fss%2Fc%2Fu001.abc111&data=05"
        )
        wrapped_job2 = (
            "https://jpn01.safelinks.protection.outlook.com/?url="
            "https%3A%2F%2Femail.s.seek.com.au%2Funi%2Fss%2Fc%2Fu001.abc222&data=05"
        )
        wrapped_promo = (
            "https://jpn01.safelinks.protection.outlook.com/?url="
            "https%3A%2F%2Femail.s.seek.com.au%2Fss%2Fc%2Fu001.promo&data=05"
        )
        wrapped_footer = (
            "https://jpn01.safelinks.protection.outlook.com/?url="
            "https%3A%2F%2Femail.s.seek.com.au%2Funi%2Fss%2Fc%2Fu001.footer&data=05"
        )
        md_body = (
            "[| | | | ![logo](https://bx-branding-gateway.cloud.seek.com.au/1/serpLogo)  \n"
            "---  \n"
            "Junior Estimator/Contract Administrator  \n"
            "---  \n"
            "Aspect Personnel  \n"
            "Glen Waverley, Melbourne VIC  \n"
            "$75K-$100K package  \n"
            "Recently posted](" + wrapped_job1[:60] + "\n" + wrapped_job1[60:] + ")"
            "[| | | | Estimator  \n"
            "---  \n"
            "Dimpat Constructions  \n"
            "Fairfield, Melbourne VIC](" + wrapped_job2 + ")\n"
            "[| | | | ![](https://seekcdn.com/assist.png)| Ask SEEK| | Beta\n"
            "---\n"
            "| Get full salary insight](" + wrapped_promo + ")\n"
            "[Edit frequency](" + wrapped_footer + ")\n"
        )
        ef = EmailFile(
            path="seek-outlook.html",
            platform="SEEK",
            message_id="m2",
            subject="SEEK Alert",
            sender="alert@seek.com.au",
            date="2026-12-10",
            body_html=md_body,
            body_text=md_body,
        )
        parsed = parse_jobs(ef)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].title, "Junior Estimator/Contract Administrator")
        self.assertEqual(parsed[0].company, "Aspect Personnel")
        self.assertEqual(parsed[0].location, "Glen Waverley, Melbourne VIC")
        self.assertEqual(parsed[0].link, "https://email.s.seek.com.au/uni/ss/c/u001.abc111")
        self.assertEqual(parsed[1].title, "Estimator")
        self.assertEqual(parsed[1].company, "Dimpat Constructions")

    def test_run_radar_cli_roles_override(self):
        import importlib.util
        import io
        from contextlib import redirect_stdout
        from Tests.Support import ROOT

        script = ROOT / "Skills" / "2 Radar" / "Scripts" / "RunRadar.py"
        spec = importlib.util.spec_from_file_location("run_radar_cli", script)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Config").mkdir()
            (root / "Profile").mkdir()
            (root / "Data" / "Jobs" / "Raw" / "2026-12-10").mkdir(parents=True)
            (root / "Config" / "Config.yaml").write_text("language: zh\ntarget_roles:\n  - Graduate Data Analyst\n", encoding="utf-8")
            (root / "Profile" / "Job Filters.md").write_text(FIXTURES.joinpath("Job Filters.md").read_text(encoding="utf-8"), encoding="utf-8")
            copy_tracker(root / "Data")
            raw_file = root / "Data" / "Jobs" / "Raw" / "2026-12-10" / "seek.html"
            raw_file.write_text(
                "[| | | | Junior Estimator\n---\nAspect Personnel\nMelbourne VIC](https://email.s.seek.com.au/uni/ss/c/u001.test1)\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = module.main([
                    "--raw-dir", str(raw_file.parent),
                    "--root", str(root),
                    "--roles", "Junior Estimator",
                ])
            self.assertEqual(rc, 0)
            self.assertIn("Aspect Personnel", buf.getvalue())



if __name__ == "__main__":
    unittest.main()
