from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from Tests.Support import FIXTURES, ROOT  # noqa: F401

from Lib.Answers import append_qa, lookup, lookup_many, parse_profile, parse_qa


class AnswerLookupTests(unittest.TestCase):
    def test_profile_and_memory_lookup(self):
        profile = FIXTURES / "Applicant Profile.md"
        qa = FIXTURES / "QA.md"
        result = lookup_many(
            [
                "When can you start?",
                "Do you have a driver's licence?",
                "What is your expected salary?",
                "What is your favourite colour?",
            ],
            profile,
            qa,
        )
        answers = result["answers"]
        self.assertIn("immediately", answers["When can you start?"]["answer"])
        self.assertIn("licence", answers["Do you have a driver's licence?"]["answer"].lower())
        self.assertIn("75,000", answers["What is your expected salary?"]["answer"])
        self.assertEqual(result["unknown"], ["What is your favourite colour?"])

    def test_append_then_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "QA.md"
            append_qa(path, "Are you willing to undergo a medical check?", "Yes", job_no="002")
            items = parse_qa(path)
            hit = lookup("Would you agree to a medical exam?", items)
            self.assertIsNotNone(hit)
            self.assertEqual(hit.answer, "Yes")


if __name__ == "__main__":
    unittest.main()
