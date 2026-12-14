from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from Tests.Support import FIXTURES, ROOT  # noqa: F401

from Lib.Docs import build_cover_letter_pdf, check_letter, split_paragraphs, word_count


class LetterTests(unittest.TestCase):
    def test_good_letter_and_one_page_pdf(self):
        text = (FIXTURES / "Cover Letter Ok.txt").read_text(encoding="utf-8")
        paragraphs = split_paragraphs(text)
        self.assertGreaterEqual(len(paragraphs), 4, paragraphs)
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "cover letter - Northbrook Finance.pdf"
            build_cover_letter_pdf(text, pdf, candidate_name="Alex Example")
            self.assertTrue(pdf.is_file())
            result = check_letter(text, banned_names=["Acme Heavy Industries"], pdf_path=pdf)
            if not result.ok:
                self.fail(result.as_dict())
            self.assertEqual(result.page_count, 1)

    def test_bad_letter_fails_placeholders_and_banned_name(self):
        text = (FIXTURES / "Cover Letter Bad.txt").read_text(encoding="utf-8")
        result = check_letter(text, banned_names=["Acme Heavy Industries"])
        self.assertFalse(result.ok)
        joined = " ".join(result.errors)
        self.assertIn("[Position Title]", joined)
        self.assertIn("Acme Heavy Industries", joined)

    def test_word_count(self):
        self.assertEqual(word_count("Hello, world — I am here."), 5)

    def test_rejects_template_paragraph_notes(self):
        text = (FIXTURES / "Cover Letter Ok.txt").read_text(encoding="utf-8")
        text = text.replace(
            "My skills in financial reporting can help me contribute to this role.",
            "My skills in financial reporting (in Paragraph 3) can help me contribute to this role.",
        )
        result = check_letter(text)
        self.assertFalse(result.ok)
        self.assertTrue(any("in Paragraph" in err for err in result.errors), result.errors)

    def test_merge_long_p3_closing_sentence_into_paragraph_3(self):
        text = (FIXTURES / "Cover Letter Ok.txt").read_text(encoding="utf-8")
        text = text.replace(
            "This skill would help me contribute to Northbrook Finance from day one.",
            (
                "Manual take-offs, quote levelling and tender submission tasks can be completed "
                "much faster with AI, saving labour costs. I can build such workflows for Northbrook Finance."
            ),
        )
        paragraphs = split_paragraphs(text)
        self.assertEqual(len(paragraphs), 4)
        self.assertIn("saving labour costs.", paragraphs[2])
        self.assertTrue(paragraphs[3].startswith("In summary,"))


if __name__ == "__main__":
    unittest.main()
