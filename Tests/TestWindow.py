from __future__ import annotations

import unittest
from datetime import datetime

from Tests.Support import ROOT  # noqa: F401

from Lib.Window import ZoneInfo, join_window, previous_day_window


class WindowTests(unittest.TestCase):
    def test_previous_day_is_full_local_day(self):
        tz = ZoneInfo("Australia/Melbourne")
        now = datetime(2026, 11, 19, 6, 15, tzinfo=tz)
        start, end = previous_day_window(now, tz)
        self.assertEqual(start.isoformat(), "2026-11-18T00:00:00+11:00")
        self.assertEqual(end.date().isoformat(), "2026-11-18")
        self.assertEqual(end.hour, 23)
        self.assertEqual(end.minute, 59)

    def test_windows_join_end_to_end(self):
        tz = ZoneInfo("Australia/Melbourne")
        planned_start, planned_end = previous_day_window(datetime(2026, 11, 19, 6, 15, tzinfo=tz), tz)
        # Yesterday we stopped at 18 Nov 12:00, so today's planned window should start there.
        last = datetime(2026, 11, 18, 12, 0, tzinfo=tz)
        start, end = join_window(planned_start, planned_end, last)
        self.assertEqual(start, last)
        self.assertEqual(end, planned_end)
        # A completed window is left as planned (rerun is allowed).
        start, end = join_window(planned_start, planned_end, planned_end)
        self.assertEqual(start, planned_start)


if __name__ == "__main__":
    unittest.main()
