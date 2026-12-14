from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from Tests.Support import ROOT, copy_tracker  # noqa: F401

from Lib.Docs import check_letter
from Lib.Letter import format_pdf_ready_message, make_pdf, render_cover_letter
from Lib.Outline import OutlineError
from Lib.Tracker import add_row, load_rows


SAMPLE = {
    "job_no": "002",
    "company": "Riverbank Projects Pty Ltd",
    "job_title": "Junior Engineer",
    "city": "Melbourne",
    "degree": "Bachelor of Engineering (Civil)",
    "school": "Example University",
    "name": "Alex Example",
    "date": "19 November 2026",
    "requirements": [
        "Coordinate consultants and keep delivery programmes current.",
        "Carry out design checks and record assumptions.",
        "Control drawings and keep revisions consistent.",
    ],
    "skills": [
        {
            "name": "Project coordination",
            "bullet": "I coordinated consultants and internal reviewers so that comments were collected in one place. I updated the delivery programme when dates changed, and I told the team the same day. I also prepared a short weekly note so that everyone could see what was due next.",
        },
        {
            "name": "Technical calculations",
            "bullet": "I carried out design checks and wrote down the assumptions in a calculation note. I reviewed the figures against the project criteria before they were issued. I then filed the note so that later checks could follow the same steps.",
        },
        {
            "name": "Drawing control",
            "bullet": "I kept drawing registers and issue sheets so that each revision was easy to find. I checked that the latest set was the one in use before a package went out. I also recorded who had received each issue, so that outdated drawings were less likely to be used.",
        },
    ],
    "strongest": {
        "name": "Documentation",
        "bullet": "I built a standard document pack that the team could reuse for each issue. This cut the time needed to prepare a revision set, because the structure and headings were already in place. The pack was adopted by the team, and later issues followed the same format.",
    },
}

EXPECTED_LETTER = """19 November 2026

Hiring Manager
Riverbank Projects Pty Ltd
Melbourne

Re: Application for Junior Engineer

Dear Hiring Manager,

I am applying for the Junior Engineer position at Riverbank Projects Pty Ltd. I hold a Bachelor of Engineering (Civil) from Example University. My skills in documentation can help me contribute to this role. I also have relevant experience in project coordination, technical calculations and drawing control, which closely match this role.

My relevant experience is as follows:
- Project coordination: I coordinated consultants and internal reviewers so that comments were collected in one place. I updated the delivery programme when dates changed, and I told the team the same day. I also prepared a short weekly note so that everyone could see what was due next.
- Technical calculations: I carried out design checks and wrote down the assumptions in a calculation note. I reviewed the figures against the project criteria before they were issued. I then filed the note so that later checks could follow the same steps.
- Drawing control: I kept drawing registers and issue sheets so that each revision was easy to find. I checked that the latest set was the one in use before a package went out. I also recorded who had received each issue, so that outdated drawings were less likely to be used.

Beyond these, my most outstanding ability is documentation.
- Documentation: I built a standard document pack that the team could reuse for each issue. This cut the time needed to prepare a revision set, because the structure and headings were already in place. The pack was adopted by the team, and later issues followed the same format.

This skill would help me contribute to Riverbank Projects Pty Ltd from day one.

In summary, I can bring project coordination, technical calculations, drawing control and documentation to Riverbank Projects Pty Ltd. I would welcome the opportunity to discuss my application in an interview. Thank you for your time and consideration.

Kind regards,
Alex Example
"""


class LetterTests(unittest.TestCase):
    def test_render_fills_the_fixed_template(self):
        text = render_cover_letter(SAMPLE)
        self.assertEqual(text, EXPECTED_LETTER)
        result = check_letter(text)
        if not result.ok:
            self.fail(result.as_dict())
        self.assertEqual(len(result.paragraphs), 4)

    def test_missing_letter_fields_and_skill_count(self):
        bad = dict(SAMPLE)
        bad["degree"] = ""
        with self.assertRaises(OutlineError) as missing:
            render_cover_letter(bad)
        self.assertIn("Missing degree", str(missing.exception))
        short = dict(SAMPLE)
        short["skills"] = SAMPLE["skills"][:2]
        with self.assertRaises(OutlineError):
            render_cover_letter(short)

    def test_pdf_pipeline_and_user_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "Data" / "Cover Letter" / "002 Riverbank Projects"
            payload = make_pdf(SAMPLE, folder, root=root, language="zh")
            self.assertTrue(payload["ok"], payload["check"])
            self.assertEqual(payload["check"]["page_count"], 1)
            self.assertTrue(payload["pdf"].is_file())
            self.assertEqual(payload["letter_text"].read_text(encoding="utf-8"), EXPECTED_LETTER)
            expected = "\n\n".join(
                [
                    "002 Riverbank Projects 的 Cover Letter 已生成，PDF 正好一页。",
                    "路径：Data/Cover Letter/002 Riverbank Projects/Cover Letter - Riverbank Projects.pdf",
                    "请打开看一下。要改哪里直接告诉我，或回复定稿。",
                ]
            )
            self.assertEqual(payload["message"], expected)
            english = format_pdf_ready_message(
                "002",
                "Riverbank Projects Pty Ltd",
                payload["pdf"],
                "en",
                root=root,
                page_count=1,
            )
            self.assertIn("The Cover Letter for 002 Riverbank Projects is ready.", english)
            self.assertIn("The PDF is exactly one page.", english)
            self.assertIn("or reply finalize to approve the final version.", english)

    def test_script_prints_message_and_sets_status(self):
        import importlib.util

        script = ROOT / "Skills" / "3 Writer" / "Scripts" / "MakePDF.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tracker = copy_tracker(root / "Data")
            # copy_tracker writes dest_dir/tracker.xlsx; move into Data/
            if tracker.parent != root / "Data":
                pass
            job_no = add_row(
                tracker,
                {
                    "Job No.": "002",
                    "Company": "Riverbank Projects Pty Ltd",
                    "Job Title": "Junior Engineer",
                    "Platform": "LinkedIn",
                    "Application Method": "Platform",
                    "Status": "Drafting",
                },
            )
            self.assertEqual(job_no, "002")
            source = root / "Outline.json"
            source.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
            spec = importlib.util.spec_from_file_location("make_pdf_cli", script)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)
            import io
            from contextlib import redirect_stdout

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = module.main(
                    ["--input", str(source), "--root", str(root), "--language", "zh"]
                )
            self.assertEqual(code, 0, buf.getvalue())
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows["002"]["Status"], "Approved")
            self.assertIn("002 Riverbank Projects 的 Cover Letter 已定稿。", buf.getvalue())
            pdf = (
                root
                / "Data"
                / "Cover Letter"
                / "002 Riverbank Projects"
                / "Cover Letter - Riverbank Projects.pdf"
            )
            self.assertTrue(pdf.is_file())

    def test_cover_letter_config_hydrates_fixed_and_custom_closing(self):
        import yaml

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Profile").mkdir(parents=True)
            cfg = {
                "sign_off_name": "Alex Example",
                "paragraph_refs": True,
                "closing_rights_sentence": (
                    "I hold full working rights, "
                    "a full VIC driver licence and a Working with Children Check."
                ),
                "require_custom_closing": True,
                "strongest_default": {
                    "name": "using AI to reduce costs and improve efficiency",
                    "bullet": (
                        "I developed an AI workflow for project estimating that automated manual take-offs, "
                        "cutting hands-on time per project from 1–2 hours to about 15 minutes with 91–100% accuracy. "
                        "I also built workflows for staff timesheets, financial document management and client follow-up. "
                        "These workflows enable fewer staff to handle the same workload, thereby reducing labour costs."
                    ),
                },
                "fixed_skills": [
                    {
                        "name": "Teamwork and communication",
                        "bullet": (
                            "At my last company, I worked closely with the finance officer to build a financial document management workflow. "
                            "I coordinated material procurement and subcontractor scheduling for projects, which helped projects finish on time. "
                            "I also wrote formal reports and developed an AI workflow that generates formal quotation documents."
                        ),
                    }
                ],
            }
            (root / "Profile" / "Cover Letter Config.yaml").write_text(
                yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8"
            )
            outline = {
                "job_no": "001",
                "company": "Aspect Personnel",
                "job_title": "Junior Estimator",
                "city": "Sampleton VIC",
                "degree": "Bachelor of Engineering (Civil)",
                "school": "Example State University",
                "name": "Alex Example",
                "date": "11 December 2026",
                "requirements": ["Quantity take-offs", "Procurement", "Communication"],
                "skills": [
                    SAMPLE["skills"][0],
                    SAMPLE["skills"][1],
                    {"name": "Teamwork and communication", "fixed": True},
                ],
                "strongest": {
                    "name": "",
                    "fixed": True,
                    "closing": (
                        "Manual take-offs, tender pricing and subcontractor quote follow-ups can all be completed "
                        "much faster with AI, saving labour costs. I can build such workflows for Aspect Personnel."
                    ),
                },
            }
            folder = root / "Data" / "Cover Letter" / "001 Aspect Personnel"
            payload = make_pdf(outline, folder, root=root, language="zh")
            self.assertTrue(payload["ok"], payload["check"])
            letter = payload["text"]
            self.assertIn("(Paragraph 3)", letter)
            self.assertIn("(Paragraph 2)", letter)
            self.assertIn("full working rights", letter)
            self.assertIn("Kind regards,\nAlex Example", letter)
            self.assertIn("saving labour costs. I can build such workflows for Aspect Personnel.", letter)
            self.assertEqual(len(payload["check"]["paragraphs"]), 4)

            # Rejects generic "from day one" when require_custom_closing is true
            bad = dict(outline)
            bad["strongest"] = {"name": "", "fixed": True}
            with self.assertRaises(OutlineError):
                render_cover_letter(bad, root=root)


if __name__ == "__main__":
    unittest.main()
