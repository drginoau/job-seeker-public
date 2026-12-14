from __future__ import annotations

import unittest

from Tests.Support import ROOT  # noqa: F401  (puts ROOT on sys.path)

from Lib.Status import APPLIED_OR_LATER, Status, is_applied_or_later, is_rejected


class StatusTests(unittest.TestCase):
    def test_parse_is_case_insensitive(self):
        self.assertEqual(Status.parse("drafts ready"), Status.DRAFTS_READY)
        self.assertEqual(Status.parse("Ready to Submit"), Status.READY_TO_SUBMIT)
        self.assertEqual(Status.parse(Status.PICKED), Status.PICKED)

    def test_unknown_status_raises(self):
        with self.assertRaises(ValueError):
            Status.parse("Almost done")

    def test_applied_or_later(self):
        self.assertTrue(is_applied_or_later(Status.CONTACTED))
        self.assertFalse(is_applied_or_later(Status.READY_TO_SUBMIT))
        self.assertEqual(
            {item.value for item in APPLIED_OR_LATER},
            {"Applied", "Outreach Drafted", "Contacted", "Replied"},
        )

    def test_rejected(self):
        self.assertTrue(is_rejected(Status.SKIPPED))
        self.assertFalse(is_rejected(Status.FOUND))


if __name__ == "__main__":
    unittest.main()
