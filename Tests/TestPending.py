from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from Tests.Support import ROOT  # noqa: F401

from Lib.Pending import add_item, clear_item, open_items


class PendingTests(unittest.TestCase):
    def test_add_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Pending.md"
            first = add_item(path, ask="Look at job 002?", job_no="002", status="Discuss")
            second = add_item(path, ask="Approve the letter?", job_no="002", status="Drafts Ready")
            self.assertEqual(first, "P-001")
            self.assertEqual(second, "P-002")
            open_ = open_items(path)
            self.assertEqual(len(open_), 2)
            clear_item(path, "P-001", result="picked")
            open_ = open_items(path)
            self.assertEqual([item["id"] for item in open_], ["P-002"])


if __name__ == "__main__":
    unittest.main()
