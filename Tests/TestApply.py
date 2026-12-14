from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from Tests.Support import FIXTURES, ROOT, copy_tracker  # noqa: F401

from Lib.Apply import (
    FormAnswerError,
    ask_prompt,
    assert_english_answer,
    format_applied_confirmation,
    format_ask_unknowns,
    format_pre_submit_report,
    lookup_form,
    record_user_answers,
)
from Lib.Tracker import add_row, load_rows


class ApplyMessageTests(unittest.TestCase):
    def test_ask_unknowns_zh_and_all_found(self):
        text = format_ask_unknowns(
            "002",
            "Riverbank Projects Pty Ltd",
            ["What is your notice period?", "What is your salary expectation?"],
            "zh",
        )
        expected = "\n\n".join(
            [
                "002 Riverbank Projects 的申请表里，有几项我这边没有现成的答案。请逐条回复。收到后我会继续填，不会提交。",
                "1. 通知期多长？",
                "2. 期望薪资是多少？",
            ]
        )
        self.assertEqual(text, expected)
        all_found = format_ask_unknowns("002", "Riverbank Projects Pty Ltd", [], "zh")
        self.assertIn("所需答案都已在档案里找到", all_found)
        self.assertIn("不会提交", all_found)

    def test_pre_submit_report_and_applied_confirmation(self):
        found = {
            "When can you start?": {
                "question": "何时可以到岗",
                "answer": "immediately",
                "source": "profile",
            }
        }
        unknown = ["What is your salary expectation?"]
        text = format_pre_submit_report(
            "002",
            "Riverbank Projects Pty Ltd",
            found,
            unknown,
            "zh",
        )
        expected = "\n\n".join(
            [
                "002 Riverbank Projects 的申请已填到提交前，没有点击 Submit。",
                "状态：已填完",
                "空白或待确认：",
                "- 期望薪资是多少？",
                "请打开核对，确认无误后自己提交。提交后告诉我。",
            ]
        )
        self.assertEqual(text, expected)
        self.assertNotIn("已按档案填写的项目", text)
        self.assertNotIn("截图：", text)
        self.assertNotIn("Filled from the file", text)
        english = format_applied_confirmation("002", "Riverbank Projects Pty Ltd", "2026-11-19", "en")
        self.assertEqual(
            english,
            "002 Riverbank Projects has been marked as applied.\n\nTracker status: Applied. Applied date: 2026-11-19.",
        )
        chinese = format_applied_confirmation("002", "Riverbank Projects Pty Ltd", "2026-11-19", "zh")
        self.assertEqual(
            chinese,
            "002 Riverbank Projects 已记为已投递。\n\n进度表状态：Applied。申请日期：2026-11-19。",
        )


class ApplyPipelineTests(unittest.TestCase):
    def test_scripts_ask_report_and_mark_applied(self):
        import importlib.util
        import io
        from contextlib import redirect_stdout

        def load(name: str, path: Path):
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)
            return module

        questions = [
            "What is your full name?",
            "When can you start?",
            "What is your notice period?",
            "What is your salary expectation?",
        ]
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
                    "Status": "Approved",
                },
            )
            profile_dir = root / "Profile"
            memory_dir = root / "Data" / "Memory"
            profile_dir.mkdir(parents=True, exist_ok=True)
            memory_dir.mkdir(parents=True, exist_ok=True)
            (profile_dir / "Applicant Profile.md").write_text(
                (FIXTURES / "Applicant Profile.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (memory_dir / "QA.md").write_text("# Form answer memory\n\n（尚无记录）\n", encoding="utf-8")

            prepare = load("prepare_apply_cli", ROOT / "Skills" / "4 Apply" / "Scripts" / "PrepareApply.py")
            report = load("report_apply_cli", ROOT / "Skills" / "4 Apply" / "Scripts" / "ReportApply.py")
            confirm = load("confirm_applied_cli", ROOT / "Skills" / "4 Apply" / "Scripts" / "ConfirmApplied.py")
            q_args = [item for q in questions for item in ("--question", q)]

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = prepare.main(["--job-no", job_no, "--root", str(root), "--language", "zh", *q_args])
            self.assertEqual(code, 0, buf.getvalue())
            ask = buf.getvalue().strip()
            self.assertIn("没有现成的答案", ask)
            self.assertIn("1. 通知期多长？", ask)
            self.assertIn("2. 期望薪资是多少？", ask)
            self.assertNotIn("What is your notice period?", ask)
            self.assertNotIn("What is your salary expectation?", ask)
            self.assertNotIn("全名是？", ask)
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows[job_no]["Status"], "Filling")

            record = load("record_answers_cli", ROOT / "Skills" / "4 Apply" / "Scripts" / "RecordAnswers.py")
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
                        "--answer",
                        "What is your notice period?=Two weeks",
                    ]
                )
            self.assertEqual(code, 0, buf.getvalue())
            recorded = buf.getvalue().strip()
            self.assertIn("期望薪资是多少？", recorded)
            self.assertNotIn("通知期多长？", recorded)
            qa_text = (memory_dir / "QA.md").read_text(encoding="utf-8")
            self.assertIn("Two weeks", qa_text)
            self.assertIn("What is your notice period?", qa_text)

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = report.main(["--job-no", job_no, "--root", str(root), "--language", "zh"])
            self.assertEqual(code, 0, buf.getvalue())
            report_text = buf.getvalue().strip()
            self.assertIn("没有点击 Submit", report_text)
            self.assertIn("请打开核对，确认无误后自己提交。提交后告诉我。", report_text)
            self.assertIn("期望薪资是多少？", report_text)
            self.assertNotIn("已按档案填写的项目", report_text)
            self.assertNotIn("What is your full name?", report_text)
            self.assertNotIn("通知期多长？", report_text)
            self.assertNotIn("截图：", report_text)
            shot = (
                root
                / "Data"
                / "cover letter"
                / "002 Riverbank Projects"
                / "Application screenshot - Riverbank Projects.png"
            )
            self.assertFalse(shot.exists())
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows[job_no]["Status"], "Ready to Submit")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = confirm.main(
                    ["--job-no", job_no, "--root", str(root), "--language", "zh", "--date", "2026-11-19"]
                )
            self.assertEqual(code, 0, buf.getvalue())
            self.assertEqual(
                buf.getvalue().strip(),
                "002 Riverbank Projects 已记为已投递。\n\n进度表状态：Applied。申请日期：2026-11-19。",
            )
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows[job_no]["Status"], "Applied")
            self.assertEqual(str(rows[job_no]["Applied"]), "Yes")
            self.assertEqual(str(rows[job_no]["Applied Date"]), "2026-11-19")


class ApplyLookupTests(unittest.TestCase):
    def test_default_questions_split_found_and_unknown(self):
        # The product fixture profile has the usual facts; fixture QA.md also has a salary.
        # An empty memory file should leave salary and experience unknown.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Profile").mkdir()
            (root / "Data" / "Memory").mkdir(parents=True)
            (root / "Profile" / "Applicant Profile.md").write_text(
                (FIXTURES / "Applicant Profile.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (root / "Data" / "Memory" / "QA.md").write_text("# Form answer memory\n\n", encoding="utf-8")
            result = lookup_form(
                [
                    "What is your full name?",
                    "When can you start?",
                    "What is your salary expectation?",
                    "How many years of relevant experience do you have?",
                ],
                root,
            )
            self.assertIn("What is your full name?", result["answers"])
            self.assertIn("When can you start?", result["answers"])
            self.assertEqual(
                result["unknown"],
                [
                    "What is your salary expectation?",
                    "How many years of relevant experience do you have?",
                ],
            )


class ApplyLanguageTests(unittest.TestCase):
    def test_ask_prompts_are_localized(self):
        self.assertEqual(ask_prompt("What is your notice period?", "zh"), "通知期多长？")
        self.assertEqual(ask_prompt("What is your salary expectation?", "zh"), "期望薪资是多少？")
        self.assertEqual(ask_prompt("How many years of relevant experience do you have?", "zh"), "相关工作经验有多少年？")
        self.assertEqual(ask_prompt("Gender (EEO, optional)", "zh"), "性别是？（平等就业调查，可不填）")
        self.assertEqual(ask_prompt("What is your notice period?", "en"), "What is your notice period?")

    def test_english_form_rejects_cjk_answers(self):
        with self.assertRaises(FormAnswerError):
            assert_english_answer("两周", "What is your notice period?")
        assert_english_answer("Two weeks", "What is your notice period?")

    def test_lookup_treats_cjk_profile_answers_as_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "Profile"
            memory = root / "Data" / "Memory"
            profile.mkdir(parents=True)
            memory.mkdir(parents=True)
            (profile / "Applicant Profile.md").write_text(
                "# 用户基本情况\n\n## 记录\n\n- 姓名：Alex Example\n- 能否搬迁、可接受的通勤范围：不能搬迁\n",
                encoding="utf-8",
            )
            (memory / "QA.md").write_text("# Form answer memory\n\n", encoding="utf-8")
            result = lookup_form(["What is your full name?", "Are you able to relocate?"], root)
            self.assertIn("What is your full name?", result["answers"])
            self.assertEqual(result["answers"]["What is your full name?"]["answer"], "Alex Example")
            self.assertIn("Are you able to relocate?", result["unknown"])
            self.assertNotIn("Are you able to relocate?", result["answers"])

    def test_record_user_answers_writes_qa_and_rejects_cjk(self):
        with tempfile.TemporaryDirectory() as tmp:
            qa = Path(tmp) / "QA.md"
            qa.write_text("# Form answer memory\n\n", encoding="utf-8")
            record_user_answers(qa, [("What is your notice period?", "Two weeks")], job_no="002")
            text = qa.read_text(encoding="utf-8")
            self.assertIn("Two weeks", text)
            self.assertIn("What is your notice period?", text)
            with self.assertRaises(FormAnswerError):
                record_user_answers(qa, [("What is your salary expectation?", "面议")], job_no="002")
            self.assertNotIn("面议", qa.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
