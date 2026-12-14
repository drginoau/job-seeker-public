from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from Tests.Support import ROOT  # noqa: F401

from Lib.Outline import OutlineError, render_outline


SAMPLE = {
    "company": "Riverbank Projects Pty Ltd",
    "job_title": "Junior Engineer",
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

EXPECTED_ZH = "\n\n".join(
    [
        "**Riverbank Projects Pty Ltd：Junior Engineer**",
        "What the ad asks for\n\n- Coordinate consultants and keep delivery programmes current.\n\n- Carry out design checks and record assumptions.\n\n- Control drawings and keep revisions consistent.",
        "**三、Cover letter**",
        "Skill 1 Project coordination：I coordinated consultants and internal reviewers so that comments were collected in one place. I updated the delivery programme when dates changed, and I told the team the same day. I also prepared a short weekly note so that everyone could see what was due next.",
        "Skill 2 Technical calculations：I carried out design checks and wrote down the assumptions in a calculation note. I reviewed the figures against the project criteria before they were issued. I then filed the note so that later checks could follow the same steps.",
        "Skill 3 Drawing control：I kept drawing registers and issue sheets so that each revision was easy to find. I checked that the latest set was the one in use before a package went out. I also recorded who had received each issue, so that outdated drawings were less likely to be used.",
        "Strongest skill（Documentation）：I built a standard document pack that the team could reuse for each issue. This cut the time needed to prepare a revision set, because the structure and headings were already in place. The pack was adopted by the team, and later issues followed the same format.",
        "要改哪里直接告诉我，或回复定稿。",
    ]
)

EXPECTED_EN_PROMPT = "Tell me what to change, or reply finalize."


class OutlineTests(unittest.TestCase):
    def test_render_two_part_english_review(self):
        text = render_outline(SAMPLE, "zh")
        self.assertEqual(text, EXPECTED_ZH)
        self.assertIn("\n\nWhat the ad asks for\n\n- ", text)
        self.assertIn("\n\n**三、Cover letter**\n\nSkill 1 Project coordination：", text)
        self.assertIn("\n\nStrongest skill（Documentation）：", text)
        self.assertNotIn("第 1 段", text)
        self.assertNotIn("第 1 句", text)

    def test_english_prompt_and_blank_lines(self):
        text = render_outline(SAMPLE, "en")
        self.assertTrue(text.endswith(EXPECTED_EN_PROMPT))
        self.assertIn("**Riverbank Projects Pty Ltd: Junior Engineer**", text)
        self.assertEqual(text.split("\n\n")[-1], EXPECTED_EN_PROMPT)
        self.assertNotIn("要改哪里", text)

    def test_missing_fields_skill_count_and_length(self):
        with self.assertRaises(OutlineError) as missing:
            render_outline({"company": "Acme"}, "zh")
        self.assertIn("Missing job_title", str(missing.exception))
        bad = dict(SAMPLE)
        bad["skills"] = SAMPLE["skills"][:2]
        with self.assertRaises(OutlineError) as count:
            render_outline(bad, "zh")
        self.assertIn("exactly 3 skills", str(count.exception))
        long_req = dict(SAMPLE)
        long_req["requirements"] = [
            "This requirement goes on and on with far too many words to stay punchy or direct for the short list taken from the job ad."
        ]
        with self.assertRaises(OutlineError) as length:
            render_outline(long_req, "zh")
        self.assertIn("Requirement 1", str(length.exception))

    def test_rejects_strongest_bullet_starting_with_at_my_last_company(self):
        bad = dict(SAMPLE)
        bad["strongest"] = {
            "name": "Documentation",
            "bullet": "At my last company, I built a standard document pack. This cut the time needed to issue a revision set. The pack was then adopted by the team.",
        }
        with self.assertRaises(OutlineError) as err:
            render_outline(bad, "zh")
        self.assertIn("At my last company", str(err.exception))

    def test_rejects_short_skill_bullets(self):
        bad = dict(SAMPLE)
        bad["skills"] = [
            {"name": "Project coordination", "bullet": "I coordinated consultants and kept the programme current."},
            SAMPLE["skills"][1],
            SAMPLE["skills"][2],
        ]
        with self.assertRaises(OutlineError) as err:
            render_outline(bad, "zh")
        self.assertIn("Skill 1 bullet has 1 sentences", str(err.exception))

    def test_script_writes_file(self):

        import importlib.util

        script = ROOT / "Skills" / "3 Writer" / "Scripts" / "RenderOutline.py"
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "Outline.json"
            output = Path(tmp) / "outline.md"
            source.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
            spec = importlib.util.spec_from_file_location("render_outline_cli", script)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)
            code = module.main(
                ["--input", str(source), "--output", str(output), "--language", "zh", "--root", str(ROOT)]
            )
            self.assertEqual(code, 0)
            self.assertEqual(output.read_text(encoding="utf-8").strip(), EXPECTED_ZH)

    def test_script_prints_full_review_to_stdout_even_with_output_flag(self):
        import importlib.util
        import io
        from contextlib import redirect_stdout

        script = ROOT / "Skills" / "3 Writer" / "Scripts" / "RenderOutline.py"
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "Outline.json"
            output = Path(tmp) / "outline.md"
            source.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
            spec = importlib.util.spec_from_file_location("render_outline_cli_stdout", script)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = module.main(
                    ["--input", str(source), "--output", str(output), "--language", "zh", "--root", str(ROOT)]
                )
            self.assertEqual(code, 0)
            self.assertEqual(buf.getvalue().strip(), EXPECTED_ZH)


if __name__ == "__main__":
    unittest.main()
