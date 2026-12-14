from __future__ import annotations

import unittest

from Tests.Support import ROOT  # noqa: F401

from Lib.Textutil import sentence_count, short_company_name


class ShortCompanyTests(unittest.TestCase):
    def test_strips_legal_suffixes_but_keeps_group(self):
        self.assertEqual(short_company_name("Riverbank Projects Pty Ltd"), "Riverbank Projects")
        self.assertEqual(short_company_name("Example Group Pty Ltd"), "Example Group")
        self.assertEqual(short_company_name("Example Group Pty. Ltd."), "Example Group")
        self.assertEqual(short_company_name("Acme Inc"), "Acme")
        self.assertEqual(short_company_name("Acme Limited"), "Acme")
        self.assertEqual(short_company_name("Already Applied Demo Co"), "Already Applied Demo Co")
        self.assertEqual(short_company_name("Riverbank Projects"), "Riverbank Projects")

    def test_sentence_count(self):
        self.assertEqual(
            sentence_count("I did this. I did that. I also filed the note."),
            3,
        )
        self.assertEqual(
            sentence_count("I used it, e.g. a checklist. I then issued the pack. The team adopted it."),
            3,
        )


if __name__ == "__main__":
    unittest.main()
