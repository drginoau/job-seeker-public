from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from Tests.Support import ROOT, copy_tracker  # noqa: F401

from Lib.Pending import open_items
from Lib.Pick import confirm_picks, format_pick_confirmation
from Lib.Tracker import add_row, load_rows, set_status


def _add_three(path: Path) -> list[str]:
    jobs = [
        {
            "Job No.": "002",
            "Company": "Riverbank Projects Pty Ltd",
            "Job Title": "Junior Engineer",
            "Platform": "LinkedIn",
            "Application Method": "Platform",
            "Status": "Picked",
        },
        {
            "Job No.": "003",
            "Company": "Already Applied Demo Co",
            "Job Title": "Junior Engineer",
            "Platform": "SEEK",
            "Application Method": "Platform",
            "Status": "Picked",
        },
        {
            "Job No.": "004",
            "Company": "Rejected Demo Co",
            "Job Title": "Junior Engineer",
            "Platform": "SEEK",
            "Application Method": "Platform",
            "Status": "Picked",
        },
    ]
    return [add_row(path, fields) for fields in jobs]


EXPECTED_ZH = "\n\n".join(
    [
        "好，1、2、3 都可以申请。现在开始准备需要的文件。",
        "先写第 1 份：002 Riverbank Projects。",
    ]
)

EXPECTED_EN = "\n\n".join(
    [
        "OK, 1, 2 and 3 can be applied for. I will start preparing the required files now.",
        "Start with the first one: 002 Riverbank Projects.",
    ]
)


class PickConfirmationTests(unittest.TestCase):
    def test_confirm_picks_zh_and_queues_waiting_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tracker = copy_tracker(folder)
            pending = folder / "Pending.md"
            job_nos = _add_three(tracker)
            self.assertEqual(job_nos, ["002", "003", "004"])
            text = confirm_picks(
                tracker,
                job_nos,
                pending_path=pending,
                language="zh",
                indexes=["1", "2", "3"],
            )
            self.assertEqual(text, EXPECTED_ZH)
            rows = {row["Job No."]: row for row in load_rows(tracker)}
            self.assertEqual(rows["002"]["Status"], "Drafting")
            self.assertEqual(rows["003"]["Status"], "Picked")
            self.assertEqual(rows["004"]["Status"], "Picked")
            open_ = open_items(pending)
            self.assertEqual([item["job"] for item in open_], ["003", "004"])
            self.assertIn("002 Riverbank Projects", open_[0]["ask"])
            self.assertIn("003 Already Applied Demo Co", open_[0]["ask"])
            # Idempotent: do not duplicate pending items, and keep 002 out of the queue.
            confirm_picks(
                tracker,
                job_nos,
                pending_path=pending,
                language="zh",
                indexes=["1", "2", "3"],
            )
            open_again = open_items(pending)
            self.assertEqual([item["job"] for item in open_again], ["003", "004"])

    def test_english_confirmation_and_blank_lines(self):
        rows = [
            {
                "Job No.": "002",
                "Company": "Riverbank Projects Pty Ltd",
                "Job Title": "Junior Engineer",
                "Platform": "LinkedIn",
                "Application Method": "Platform",
                "Status": "Drafting",
            },
            {
                "Job No.": "003",
                "Company": "Already Applied Demo Co",
                "Job Title": "Junior Engineer",
                "Platform": "SEEK",
                "Application Method": "Platform",
                "Status": "Picked",
            },
            {
                "Job No.": "004",
                "Company": "Rejected Demo Co",
                "Job Title": "Junior Engineer",
                "Platform": "SEEK",
                "Application Method": "Platform",
                "Status": "Picked",
            },
        ]
        text = format_pick_confirmation(rows, "en", indexes=["1", "2", "3"])
        self.assertEqual(text, EXPECTED_EN)
        self.assertIn("\n\nStart with the first one:", text)
        self.assertNotIn("Method:", text)
        self.assertNotIn("途径：", text)

    def test_single_job_wording(self):
        rows = [
            {
                "Job No.": "002",
                "Company": "Riverbank Projects Pty Ltd",
                "Job Title": "Junior Engineer",
                "Platform": "LinkedIn",
                "Application Method": "Platform",
                "Status": "Drafting",
            }
        ]
        zh = format_pick_confirmation(rows, "zh", indexes=["1"])
        self.assertIn("好，1 可以申请。现在开始准备需要的文件。", zh)
        self.assertNotIn("都可以申请", zh)
        en = format_pick_confirmation(rows, "en", indexes=["1"])
        self.assertIn("OK, 1 can be applied for. I will start preparing the required files now.", en)

    def test_clears_pending_for_the_job_being_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tracker = copy_tracker(folder)
            pending = folder / "Pending.md"
            job_no = add_row(
                tracker,
                {
                    "Company": "Riverbank Projects Pty Ltd",
                    "Job Title": "Junior Engineer",
                    "Platform": "LinkedIn",
                    "Application Method": "Platform",
                    "Status": "Picked",
                },
            )
            from Lib.Pending import add_item

            add_item(pending, ask="old queue item", job_no=job_no, status="Picked")
            confirm_picks(tracker, [job_no], pending_path=pending, language="zh", indexes=["1"])
            self.assertEqual(open_items(pending), [])
            self.assertEqual(load_rows(tracker)[-1]["Status"], "Drafting")


if __name__ == "__main__":
    unittest.main()
