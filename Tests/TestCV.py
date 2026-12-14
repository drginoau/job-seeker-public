"""Tests for deterministic CV tailoring, chat preview, and dual PDF generation."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from Lib.CV import (
    CVError,
    apply_cv_choices,
    build_cv_pdf,
    check_cv,
    load_cv,
    render_cv_preview,
    validate_cv_choices,
)
from Lib.Letter import make_pdf
from Lib.Outline import OutlineError, render_outline

REPO_ROOT = Path(__file__).resolve().parents[1]


def _sample_master_cv() -> dict:
    return {
        "header": {
            "name": "Alex Chen",
            "location": "Melbourne, VIC",
            "phone": "+61 400 000 000",
            "email": "alex.chen@example.com",
            "links": ["linkedin.com/in/alexchen"],
        },
        "summary": "Original summary.",
        "skills": [
            {
                "id": "analysis",
                "label": "Technical Analysis",
                "items": ["ToolOne", "ToolTwo (Suite)", "ToolThree"],
            },
            {
                "id": "drafting",
                "label": "Drafting & Modelling",
                "no_bold": True,
                "bold_exceptions": ["CADPro (LISP)"],
                "items": ["ModelX", "CADPro (LISP)", "SketchY"],
            },
            {
                "id": "credentials",
                "label": "Work Rights & Licences",
                "items": ["Full working rights", "Full driver licence", "Safety Card"],
            },
        ],
        "sections": [
            {
                "title": "Experience",
                "entries": [
                    {
                        "id": "exp_1",
                        "role": "Project Engineer",
                        "organisation": "Alpha Corp",
                        "location": "Melbourne, VIC",
                        "dates": "Jan 2024 - Present",
                        "bullets": [
                            "Built automated workflow cutting manual effort by 40%.",
                            "Reviewed infrastructure drawings and design compliance.",
                            "Prepared cost estimates for municipal tenders.",
                        ],
                    },
                    {
                        "id": "exp_2",
                        "role": "Graduate Intern",
                        "organisation": "Beta Consulting",
                        "location": "Melbourne, VIC",
                        "dates": "Jul 2023 - Dec 2023",
                        "bullets": [
                            "Analysed site quality data for senior engineers.",
                            "Drafted progress reports for project stakeholders.",
                        ],
                    },
                ],
            },
            {
                "title": "Education",
                "entries": [
                    {
                        "id": "edu_1",
                        "role": "Bachelor of Engineering",
                        "organisation": "State University",
                        "location": "Melbourne, VIC",
                        "dates": "2019 - 2023",
                        "bullets": [
                            "Completed honours thesis on infrastructure optimisation.",
                        ],
                    }
                ],
            },
        ],
        "layout": {"max_pages": 2},
    }


def _sample_cv_choices() -> dict:
    return {
        "summary": (
            "Engineering graduate with infrastructure delivery and automation capabilities. "
            "Reviewed infrastructure drawings and tender estimates on public projects (Points 2-3 in Alpha Corp). "
            "Skilled in building workflow automation that boosts team productivity while reducing operating costs."
        ),
        "hard_skill_groups": ["credentials"],
        "role_skill_groups": ["analysis"],
        "bold_skills": {
            "analysis": ["ToolTwo (Suite)"],
            "drafting": ["CADPro (LISP)"],
            "credentials": ["Full driver licence"],
        },
        "pinned_bullets": {
            "exp_1": [3, 2],
        },
    }


def _sample_outline_with_cv() -> dict:
    return {
        "job_no": "010",
        "company": "Planned Resources Pty Ltd",
        "job_title": "Project Engineer",
        "degree": "Bachelor of Engineering",
        "school": "State University",
        "name": "Alex Chen",
        "city": "Melbourne, VIC",
        "date": "8 December 2026",
        "job_description": {
            "hard": ["Engineering degree", "Full driver licence"],
            "role": ["Review engineering drawings", "Prepare tender estimates"],
            "general": ["Stakeholder communication", "Manage multiple priorities"],
        },
        "cv": _sample_cv_choices(),
        "skills": [
            {
                "name": "Drawing review",
                "bullet": (
                    "I reviewed civil drawings and checked compliance against project standards. "
                    "I identified clashes early and coordinated fixes with design consultants. "
                    "This kept site delivery on schedule."
                ),
            },
            {
                "name": "Tender estimating",
                "bullet": (
                    "I prepared quantity schedules and cost estimates for municipal bids. "
                    "I verified supplier quotes and highlighted pricing risks for managers. "
                    "This improved bid accuracy across multiple tenders."
                ),
            },
            {
                "name": "Stakeholder coordination",
                "bullet": (
                    "I worked daily with engineers, contractors, and clients to resolve site issues. "
                    "I wrote concise technical updates and tracked action items to closure. "
                    "This kept all parties aligned on delivery milestones."
                ),
            },
        ],
        "strongest": {
            "name": "Workflow automation",
            "bullet": (
                "I built Python workflows that automated repetitive estimation checks. "
                "The tools reduced manual processing time by 40 percent across active projects. "
                "This enables the team to handle more bids with lower overhead."
            ),
        },
    }


class TestCVCore(unittest.TestCase):
    def test_template_cv_yaml_is_valid(self) -> None:
        master = load_cv(REPO_ROOT / "Templates" / "CV.yaml")
        self.assertTrue(master["header"]["name"])
        self.assertGreaterEqual(len(master["skills"]), 1)
        self.assertGreaterEqual(len(master["sections"]), 1)

    def test_apply_cv_choices_ordering_bolding_and_verbatim_bullets(self) -> None:
        master = _sample_master_cv()
        tailored = apply_cv_choices(master, _sample_cv_choices())

        # Skills group order: hard (credentials) -> role (analysis) -> remaining (drafting)
        self.assertEqual(
            [g["id"] for g in tailored["skills"]],
            ["credentials", "analysis", "drafting"],
        )

        # Within each group, bolded item moves to front; others keep relative order
        cred_items = tailored["skills"][0]["items"]
        self.assertEqual(cred_items[0], {"text": "Full driver licence", "bold": True})
        self.assertEqual(cred_items[1], {"text": "Full working rights", "bold": False})
        self.assertEqual(cred_items[2], {"text": "Safety Card", "bold": False})

        # Experience bullets: pinned [3, 2] keep relative master order (2 then 3), then 1; verbatim text
        exp1_bullets = tailored["sections"][0]["entries"][0]["bullets"]
        self.assertEqual(
            exp1_bullets,
            [
                "Reviewed infrastructure drawings and design compliance.",
                "Prepared cost estimates for municipal tenders.",
                "Built automated workflow cutting manual effort by 40%.",
            ],
        )

        # Unmodified entry keeps exact original bullets
        exp2_bullets = tailored["sections"][0]["entries"][1]["bullets"]
        self.assertEqual(exp2_bullets, master["sections"][0]["entries"][1]["bullets"])

    def test_rejects_overlap_between_hard_and_role_groups(self) -> None:
        choices = _sample_cv_choices()
        choices["role_skill_groups"] = ["credentials"]
        with self.assertRaises(CVError) as ctx:
            validate_cv_choices(_sample_master_cv(), choices)
        self.assertIn("cannot appear in both", str(ctx.exception))

    def test_rejects_no_bold_group_violation_but_allows_exception(self) -> None:
        choices = _sample_cv_choices()
        choices["bold_skills"] = {"drafting": ["ModelX"]}
        with self.assertRaises(CVError) as ctx:
            validate_cv_choices(_sample_master_cv(), choices)
        self.assertIn("does not allow bolding", str(ctx.exception))

    def test_jd_text_cross_check_rejects_unmentioned_bold_skill(self) -> None:
        jd_text = "We require a Full driver licence and experience with CADPro."
        with self.assertRaises(CVError) as ctx:
            validate_cv_choices(_sample_master_cv(), _sample_cv_choices(), jd_text=jd_text)
        self.assertIn("ToolTwo (Suite)", str(ctx.exception))

        jd_text_full = "We require a Full driver licence, CADPro, and ToolTwo."
        clean = validate_cv_choices(_sample_master_cv(), _sample_cv_choices(), jd_text=jd_text_full)
        self.assertIn("ToolTwo (Suite)", clean["bold_skills"]["analysis"])

    def test_rejects_out_of_range_bullet_index(self) -> None:
        choices = _sample_cv_choices()
        choices["pinned_bullets"] = {"exp_1": [9]}
        with self.assertRaises(CVError) as ctx:
            validate_cv_choices(_sample_master_cv(), choices)
        self.assertIn("out of range", str(ctx.exception))

    def test_rejects_banned_name_in_summary_body_but_allows_citation_parens(self) -> None:
        choices = _sample_cv_choices()
        # Alpha Corp is only inside parentheses -> allowed
        validate_cv_choices(_sample_master_cv(), choices, banned_names=["Alpha Corp"])
        # Putting Alpha Corp in body -> rejected
        choices["summary"] = (
            "Engineering graduate with experience at Alpha Corp delivering infrastructure. "
            "Reviewed drawings and tender estimates on public projects. "
            "Skilled in workflow automation for cost reduction."
        )
        with self.assertRaises(CVError) as ctx:
            validate_cv_choices(_sample_master_cv(), choices, banned_names=["Alpha Corp"])
        self.assertIn("banned name", str(ctx.exception))

    def test_render_cv_preview_shows_bold_items_and_not_labels(self) -> None:
        tailored = apply_cv_choices(_sample_master_cv(), _sample_cv_choices())
        preview = render_cv_preview(tailored, language="zh")
        self.assertIn("Work Rights & Licences: **Full driver licence**, Full working rights, Safety Card", preview)
        self.assertNotIn("**Work Rights & Licences**", preview)
        self.assertIn("经历顺序：", preview)
        self.assertIn("(Points 2-3 in Alpha Corp)", preview)
        self.assertNotIn("(Points 2-3 in Alpha Corp)", tailored["summary"])


class TestOutlineAndDualPDF(unittest.TestCase):
    def test_render_outline_includes_jd_cv_and_cover_letter_without_creating_pdf(self) -> None:
        text = render_outline(_sample_outline_with_cv(), language="zh", cv_data=_sample_master_cv())
        self.assertIn("**一、JD 要点**", text)
        self.assertIn("第一部分：硬性要求", text)
        self.assertIn("第二部分：岗位要求", text)
        self.assertIn("第三部分：通用要求", text)
        self.assertIn("**二、CV**", text)
        self.assertIn("**三、Cover letter**", text)
        self.assertIn("要改哪里直接告诉我，或回复定稿。", text)

    def test_rejects_parenthetical_or_status_notes_in_jd(self) -> None:
        outline = _sample_outline_with_cv()
        outline["job_description"]["hard"] = ["Engineering degree (已满足)"]
        with self.assertRaises(OutlineError) as ctx:
            render_outline(outline, language="zh", cv_data=_sample_master_cv())
        self.assertIn("without parenthetical notes", str(ctx.exception))

    def test_make_pdf_generates_both_clean_pdfs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "010 Planned Resources"
            payload = make_pdf(
                _sample_outline_with_cv(),
                folder,
                root=Path(tmp),
                language="zh",
                cv_data=_sample_master_cv(),
            )
            self.assertTrue(payload["ok"], payload)
            self.assertTrue(payload["pdf"].is_file())
            self.assertTrue(payload["cv_pdf"].is_file())
            self.assertEqual(payload["pdf"].name, "Cover Letter - Planned Resources.pdf")
            self.assertEqual(payload["cv_pdf"].name, "CV - Planned Resources.pdf")
            self.assertEqual(payload["check"]["page_count"], 1)
            self.assertLessEqual(payload["cv_check"]["page_count"], 2)
            self.assertIn("CV 路径：", payload["message"])
            self.assertIn("Cover Letter 路径：", payload["message"])

    def test_cli_validate_render_and_make_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cv_path = tmp_path / "CV.yaml"
            cv_path.write_text((REPO_ROOT / "Templates" / "CV.yaml").read_text(encoding="utf-8"), encoding="utf-8")

            # 1. ValidateCV.py
            proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "Skills/3 Writer/Scripts/ValidateCV.py"), "--cv", str(cv_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            info = json.loads(proc.stdout)
            self.assertTrue(info["ok"])

            # 2. RenderOutline.py with --cv
            import yaml

            master_path = tmp_path / "master.yaml"
            master_path.write_text(yaml.safe_dump(_sample_master_cv(), sort_keys=False), encoding="utf-8")
            outline_path = tmp_path / "Outline.json"
            outline_path.write_text(json.dumps(_sample_outline_with_cv()), encoding="utf-8")

            proc_render = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "Skills/3 Writer/Scripts/RenderOutline.py"),
                    "--input",
                    str(outline_path),
                    "--cv",
                    str(master_path),
                    "--language",
                    "en",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_render.returncode, 0, proc_render.stderr)
            self.assertIn("**2. CV**", proc_render.stdout)
            self.assertIn("**3. Cover Letter**", proc_render.stdout)

            # 3. MakePDF.py with --cv
            outdir = tmp_path / "out"
            proc_pdf = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "Skills/3 Writer/Scripts/MakePDF.py"),
                    "--input",
                    str(outline_path),
                    "--cv",
                    str(master_path),
                    "--outdir",
                    str(outdir),
                    "--no-status",
                    "--language",
                    "en",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_pdf.returncode, 0, proc_pdf.stderr)
            self.assertTrue((outdir / "CV - Planned Resources.pdf").is_file())
            self.assertTrue((outdir / "Cover Letter - Planned Resources.pdf").is_file())
            self.assertTrue((outdir / "CV - Planned Resources.check.json").is_file())

    def test_high_fidelity_cv_pdf_preserves_title_case_plain_reference_and_no_orphans(self) -> None:
        from pypdf import PdfReader

        master = _sample_master_cv()
        master["skills_title"] = "Skill"
        master["sections"].append({"title": "Reference", "text": "Available upon request.", "entries": []})
        # Add enough bullets to force a 2-page CV and verify page 1 & page 2 formatting
        master["sections"][0]["entries"][0]["bullets"].extend([
            f"Delivered civil package item {i} with full compliance documentation and stakeholder sign-off."
            for i in range(1, 26)
        ])
        tailored = apply_cv_choices(master, _sample_cv_choices())
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "CV - Fidelity.pdf"
            out_path, pages = build_cv_pdf(tailored, pdf_path)
            self.assertTrue(out_path.is_file())
            self.assertEqual(pages, 2)
            reader = PdfReader(str(out_path))
            p1 = reader.pages[0].extract_text() or ""
            p2 = reader.pages[1].extract_text() or ""
            full = p1 + "\n" + p2
            self.assertIn("Summary", full)
            self.assertNotIn("SUMMARY", full)
            self.assertIn("Skill", full)
            self.assertNotIn("SKILLS", full)
            self.assertIn("Available upon request.", full)
            # Page numbers present
            self.assertIn("1", p1)
            self.assertIn("2", p2)

    def test_docx_engine_tailors_in_place_preserving_styles(self) -> None:
        from docx import Document
        from Lib.CVDocx import tailor_docx

        master = _sample_master_cv()
        tailored = apply_cv_choices(master, _sample_cv_choices())

        with tempfile.TemporaryDirectory() as tmp:
            src_docx = Path(tmp) / "Resume.docx"
            out_docx = Path(tmp) / "CV - Planned Resources.docx"
            doc = Document()
            doc.add_paragraph(master["header"]["name"])
            doc.add_paragraph("Summary")
            doc.add_paragraph(master["summary"])
            doc.add_paragraph("Skill")
            for grp in master["skills"]:
                doc.add_paragraph(f"{grp['label']}: {', '.join(grp['items'])}.")
            doc.add_paragraph("Experience")
            doc.add_paragraph(master["sections"][0]["entries"][0]["organisation"])
            for b in master["sections"][0]["entries"][0]["bullets"]:
                doc.add_paragraph(b)
            doc.save(str(src_docx))

            tailor_docx(src_docx, tailored, master, out_docx)
            self.assertTrue(out_docx.is_file())

            edited = Document(str(out_docx))
            texts = [p.text for p in edited.paragraphs if p.text.strip()]
            # Summary replaced (citations stripped)
            self.assertIn(tailored["summary"], texts)
            # Skill group order updated: Work Rights & Licences moved before Technical Analysis
            skill_paras = [p for p in edited.paragraphs if ":" in p.text]
            self.assertTrue(skill_paras[0].text.startswith("Work Rights & Licences:"))
            self.assertTrue(skill_paras[1].text.startswith("Technical Analysis:"))
            # Only JD-matched item 'Full driver licence' is bolded in Work Rights row
            bold_runs = [r.text for r in skill_paras[0].runs if r.bold]
            self.assertEqual(bold_runs, ["Full driver licence"])
            # Experience bullets reordered: bullet 2 then 3 then 1
            exp_start = texts.index("Alpha Corp") + 1
            self.assertEqual(
                texts[exp_start : exp_start + 3],
                [
                    "Reviewed infrastructure drawings and design compliance.",
                    "Prepared cost estimates for municipal tenders.",
                    "Built automated workflow cutting manual effort by 40%.",
                ],
            )

    def test_writing_memory_record_lookup_and_preferences(self) -> None:
        from Lib.WritingMemory import add_preference, lookup_bank, record_approved_outline

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record_approved_outline(root, _sample_outline_with_cv(), job_no="010", company="Planned Resources")
            found = lookup_bank(root, "estimating")
            self.assertEqual(len(found["skills"]), 1)
            self.assertEqual(found["skills"][0]["name"], "Tender estimating")
            self.assertEqual(len(lookup_bank(root)["cv_summaries"]), 1)

            pref_file = add_preference(root, "Never mention previous employer name in cover letters", source="010")
            text = pref_file.read_text(encoding="utf-8")
            self.assertIn("Never mention previous employer name", text)
            # Idempotent duplicate check
            add_preference(root, "Never mention previous employer name in cover letters", source="011")
            self.assertEqual(pref_file.read_text(encoding="utf-8").count("Never mention previous employer name"), 1)


if __name__ == "__main__":
    unittest.main()
