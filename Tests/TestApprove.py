from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from Tests.Support import ROOT, copy_tracker  # noqa: F401

from Lib.Approve import approve_letter, format_after_approval
from Lib.Pending import open_items
from Lib.Tracker import add_row, load_rows, set_status


EXPECTED_ZH = "\n\n".join(
    [
        "002 Riverbank Projects 的 Cover Letter 已定稿。",
        "接下来你可以：",
        "1. 开始填 002 Riverbank Projects 的申请（途径：Platform，LinkedIn；填写时不会提交）",
        "2. 先写下一份：003 Already Applied Demo Co",
        "还在排队写材料的还有 004 Rejected Demo Co。",
        "请选 1 或 2。",
    ]
)

EXPECTED_EN = "\n\n".join(
    [
        "The Cover Letter for 002 Riverbank Projects is finalized.",
        "You can now:",
        "1. Start filling the application for 002 Riverbank Projects (method: Platform, LinkedIn; it will not be submitted)",
        "2. Write the next letter first: 003 Already Applied Demo Co",
        "004 Rejected Demo Co is still queued for writing.",
        "Please choose 1 or 2.",
    ]
)


def _add_jobs(path: Path) -> list[str]:
    nos = []
    nos.append(
        add_row(
            path,
            {
                "Job No.": "002",
                "Company": "Riverbank Projects Pty Ltd",
                "Job Title": "Junior Engineer",
                "Platform": "LinkedIn",
                "Application Method": "Platform",
                "Status": "Drafts Ready",
            },
        )
    )
    nos.append(
        add_row(
            path,
            {
                "Job No.": "003",
                "Company": "Already Applied Demo Co",
                "Job Title": "Junior Engineer",
                "Platform": "SEEK",
                "Application Method": "Platform",
                "Status": "Picked",
            },
        )
    )
    nos.append(
        add_row(
            path,
            {
                "Job No.": "004",
                "Company": "Rejected Demo Co",
                "Job Title": "Junior Engineer",
                "Platform": "SEEK",
                "Application Method": "Platform",
                "Status": "Picked",
            },
        )
    )
    return nos


class ApproveTests(unittest.TestCase):
    def test_approve_sets_status_and_prints_next_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tracker = copy_tracker(folder)
            pending = folder / "Pending.md"
            job_nos = _add_jobs(tracker)
            self.assertEqual(job_nos, ["002", "003", "004"])
            text = approve_letter(tracker, "002", language="zh", pending_path=pending)
            self.assertEqual(text, EXPECTED_ZH)
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows["002"]["Status"], "Approved")
            self.assertEqual(rows["003"]["Status"], "Picked")
            self.assertEqual(rows["004"]["Status"], "Picked")
            self.assertEqual([item["job"] for item in open_items(pending)], ["003", "004"])

    def test_english_and_no_queue(self):
        approved = {
            "Job No.": "002",
            "Company": "Riverbank Projects Pty Ltd",
            "Application Method": "Platform",
            "Platform": "LinkedIn",
            "Status": "Approved",
        }
        queued = [
            {"Job No.": "003", "Company": "Already Applied Demo Co", "Status": "Picked"},
            {"Job No.": "004", "Company": "Rejected Demo Co", "Status": "Picked"},
        ]
        self.assertEqual(format_after_approval(approved, queued, "en"), EXPECTED_EN)
        solo = format_after_approval(approved, [], "zh")
        self.assertIn("002 Riverbank Projects 的 Cover Letter 已定稿。", solo)
        self.assertIn("要现在开始填申请吗？", solo)
        self.assertNotIn("请选 1 或 2。", solo)
        self.assertNotIn("2. ", solo)


if __name__ == "__main__":
    unittest.main()
