"""Tests for unified cross-platform output shortcuts."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from Lib.Shortcuts import (
    create_output_shortcuts,
    format_shortcut_ask,
    format_shortcut_created,
    format_shortcut_skipped,
)
from Tests.Support import ROOT

CJK = re.compile(r"[\u3400-\u9fff]")


class OutputShortcutTests(unittest.TestCase):
    def _seed_workspace(self, root: Path, *, outreach_enabled: bool = True) -> None:
        root.mkdir(parents=True, exist_ok=True)
        (root / "Skills").mkdir()
        (root / "Config").mkdir()
        (root / "Templates").mkdir()
        (root / "Data").mkdir()
        (root / "README.md").write_text("readme", encoding="utf-8")
        (root / "Config" / "Config.yaml").write_text(
            f'language: "zh"\noutreach_enabled: {"true" if outreach_enabled else "false"}\n',
            encoding="utf-8",
        )
        (root / "Data" / "Tracker.xlsx").write_bytes(b"xlsx-bytes")

    def test_create_output_shortcuts_creates_links_and_saves_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            dest = base / "desktop"
            self._seed_workspace(root, outreach_enabled=True)

            res = create_output_shortcuts(root=root, dest_dir=dest, save_config=True)
            self.assertTrue(res["ok"])
            names = {item["name"] for item in res["shortcuts"]}
            self.assertIn("Job Seeker Tracker.xlsx", names)
            self.assertIn("Job Seeker Cover Letters", names)
            self.assertIn("Job Seeker Outreach", names)
            for item in res["shortcuts"]:
                self.assertTrue(Path(item["shortcut"]).exists() or Path(item["shortcut"]).is_symlink())

            cfg_text = (root / "Config" / "Config.yaml").read_text(encoding="utf-8")
            self.assertIn(f'shortcut_dir: "{dest.resolve().as_posix()}"', cfg_text)

    def test_create_output_shortcuts_skips_outreach_when_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            dest = base / "desktop"
            self._seed_workspace(root, outreach_enabled=False)

            res = create_output_shortcuts(root=root, dest_dir=dest, save_config=False)
            names = {item["name"] for item in res["shortcuts"]}
            self.assertEqual(names, {"Job Seeker Tracker.xlsx", "Job Seeker Cover Letters"})

    def test_localized_shortcut_messages(self):
        for fn in (
            lambda lang: format_shortcut_ask(lang),
            lambda lang: format_shortcut_created("/tmp/Desktop", [{"name": "Job Seeker Tracker.xlsx"}], lang),
            lambda lang: format_shortcut_skipped(lang),
        ):
            zh_msg = fn("zh")
            en_msg = fn("en")
            self.assertTrue(zh_msg.strip())
            self.assertTrue(en_msg.strip())
            self.assertFalse(CJK.search(en_msg), f"CJK leaked into EN message: {en_msg}")

    def test_cli_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "repo"
            dest = base / "desktop"
            self._seed_workspace(root, outreach_enabled=True)

            proc1 = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "Skills" / "1 Manager" / "Scripts" / "CreateOutputShortcuts.py"),
                    "--root",
                    str(root),
                    "--dest",
                    str(dest),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc1.stdout)
            self.assertTrue(payload["ok"])

            proc2 = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "Skills" / "1 Manager" / "Scripts" / "CreateTrackerShortcut.py"),
                    "--root",
                    str(root),
                    "--dest",
                    str(dest),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            payload2 = json.loads(proc2.stdout)
            self.assertTrue(payload2["ok"])
