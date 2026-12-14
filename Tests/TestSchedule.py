from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from Tests.Support import ROOT

from Lib.Paths import skill_script
from Lib.Schedule import (
    LABEL,
    TASK_NAME,
    apply_plan,
    build_plan,
    next_run,
    schtasks_create_argv,
    write_preview,
)


MEL = ZoneInfo("Australia/Melbourne")
CONFIG = {
    "schedule": {
        "enabled": True,
        "time": "06:15",
        "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    }
}


class NextRunTests(unittest.TestCase):
    def test_later_today(self):
        now = datetime(2026, 11, 20, 6, 0, tzinfo=MEL)
        got = next_run(now, "06:15", list(CONFIG["schedule"]["days"]))
        self.assertEqual(got, datetime(2026, 11, 20, 6, 15, tzinfo=MEL))

    def test_after_todays_time_goes_tomorrow(self):
        now = datetime(2026, 11, 19, 18, 36, tzinfo=MEL)
        got = next_run(now, "06:15", list(CONFIG["schedule"]["days"]))
        self.assertEqual(got, datetime(2026, 11, 20, 6, 15, tzinfo=MEL))

    def test_selected_days(self):
        now = datetime(2026, 11, 19, 18, 36, tzinfo=MEL)  # Thursday
        got = next_run(now, "06:15", ["Mon", "Wed"])
        self.assertEqual(got, datetime(2026, 11, 23, 6, 15, tzinfo=MEL))  # Monday


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 19, 18, 36, tzinfo=MEL)
        self.python = Path("/usr/bin/python3")

    def test_launchd_plist_every_day(self):
        home = Path(tempfile.mkdtemp())
        plan = build_plan(
            ROOT,
            platform="darwin",
            python=self.python,
            now=self.now,
            home=home,
            config=CONFIG,
        )
        self.assertEqual(plan.method, "launchd")
        self.assertEqual(plan.next_run, datetime(2026, 11, 20, 6, 15, tzinfo=MEL))
        plist = next(iter(plan.files.values()))
        self.assertIn(f"<string>{LABEL}</string>", plist)
        self.assertIn("<integer>6</integer>", plist)
        self.assertIn("<integer>15</integer>", plist)
        self.assertIn(str(ROOT), plist)
        self.assertIn(str(skill_script("manager", "RunDaily.py", ROOT)), plist)
        self.assertNotIn("<key>Weekday</key>", plist)
        self.assertEqual(plan.target_path, home / "Library" / "LaunchAgents" / f"{LABEL}.plist")
        self.assertEqual(plan.install_argv[1], ["launchctl", "load", str(plan.target_path)])

    def test_launchd_selected_days(self):
        cfg = {"schedule": {"enabled": True, "time": "06:15", "days": ["Mon", "Wed"]}}
        plan = build_plan(ROOT, platform="darwin", python=self.python, now=self.now, config=cfg)
        plist = next(iter(plan.files.values()))
        self.assertIn("<key>Weekday</key>", plist)
        self.assertIn("<integer>1</integer>", plist)  # Monday
        self.assertIn("<integer>3</integer>", plist)  # Wednesday

    def test_schtasks_daily_and_weekly(self):
        plan = build_plan(ROOT, platform="win32", python=self.python, now=self.now, config=CONFIG)
        self.assertEqual(plan.method, "schtasks")
        create = plan.install_argv[0]
        self.assertEqual(create[0], "schtasks")
        self.assertIn("/Create", create)
        self.assertIn(TASK_NAME, create)
        self.assertIn("/ST", create)
        self.assertIn("06:15", create)
        self.assertIn("/SC", create)
        self.assertIn("DAILY", create)
        self.assertIn("/TR", create)
        tr = create[create.index("/TR") + 1]
        self.assertIn("python3", tr)
        self.assertIn("RunDaily.py", tr)
        self.assertIn("1 Manager", tr)

        weekly = schtasks_create_argv(self.python, plan.launcher, "06:15", ["Mon", "Wed"])
        self.assertIn("WEEKLY", weekly)
        self.assertIn("MON,WED", weekly)

    def test_dry_run_writes_preview_and_does_not_install(self):
        calls: list[list[str]] = []

        def runner(argv: list[str]) -> int:
            calls.append(argv)
            return 0

        plan = build_plan(ROOT, platform="darwin", python=self.python, now=self.now, config=CONFIG)
        with tempfile.TemporaryDirectory() as tmp:
            written = write_preview(plan, Path(tmp))
            names = {path.name for path in written}
            self.assertIn("com.jobseeker.daily.plist", names)
            self.assertIn("Schedule Plan.json", names)
            self.assertTrue((Path(tmp) / "com.jobseeker.daily.plist").read_text(encoding="utf-8"))
        self.assertEqual(calls, [])
        with self.assertRaises(ValueError):
            apply_plan(plan, execute=False, runner=runner)
        self.assertEqual(calls, [])

    def test_apply_uses_injected_runner_only(self):
        calls: list[list[str]] = []

        def runner(argv: list[str]) -> int:
            calls.append(list(argv))
            return 0

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            plan = build_plan(
                ROOT,
                platform="darwin",
                python=self.python,
                now=self.now,
                home=home,
                config=CONFIG,
            )
            apply_plan(plan, execute=True, runner=runner, allow_cross_platform=True)
            self.assertTrue(plan.target_path.is_file())
            self.assertIn(LABEL, plan.target_path.read_text(encoding="utf-8"))
        self.assertEqual(calls, plan.install_argv)
        # The injected runner means launchctl was never really invoked.


class SkillFolderTests(unittest.TestCase):
    def test_unicode_skill_folders_exist_and_scripts_run(self):
        import subprocess
        import sys

        from Lib.Paths import SKILL_FOLDERS, skill_dir

        for key, folder in SKILL_FOLDERS.items():
            path = skill_dir(key, ROOT)
            self.assertTrue(path.is_dir(), path)
            self.assertEqual(path.name, folder)
            self.assertTrue((path / "SKILL.md").is_file())

        tracker = skill_script("manager", "Tracker.py", ROOT)
        self.assertIn("1 Manager", str(tracker))
        completed = subprocess.run(
            [sys.executable, str(tracker), "statuses"],
            cwd=str(ROOT),
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("Found", completed.stdout)
        self.assertIn("Applied", completed.stdout)

        preview = skill_script("manager", "SetupSchedule.py", ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            completed = subprocess.run(
                [
                    sys.executable,
                    str(preview),
                    "--root",
                    str(ROOT),
                    "--platform",
                    "darwin",
                    "--dry-run",
                    "--out",
                    tmp,
                ],
                cwd=str(ROOT),
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("launchd", completed.stdout)



if __name__ == "__main__":
    unittest.main()
