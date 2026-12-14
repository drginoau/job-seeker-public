#!/usr/bin/env python3
"""Start the assistant CLI in the product folder with the daily prompt.

Used by launchd or Task Scheduler. This script does not install a schedule.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Lib.Paths import logs_dir, project_root


def daily_prompt(root: Path) -> str:
    path = root / "Guides" / "Daily Prompt.md"
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    return (
        "Read README.md and Skills/1 Manager/SKILL.md, then run today's job seeker flow."
    )


def choose_cli() -> list[str] | None:
    override = os.environ.get("JOB_SEEKER_CLI", "").strip()
    if override:
        return [override]
    for name, args in (("claude", ["--print"]), ("codex", ["exec"])):
        found = shutil.which(name)
        if found:
            return [found, *args]
    return None


def main(argv: list[str] | None = None) -> int:
    root = project_root(ROOT)
    log_path = logs_dir(root) / "daily-run.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    prompt = daily_prompt(root)
    command = choose_cli()
    stamp = datetime.now().astimezone().isoformat()
    if command is None:
        log_path.write_text(
            f"{stamp} No assistant CLI found on PATH. "
            "If this assistant has a built-in scheduler, use that instead.\n",
            encoding="utf-8",
        )
        print("No assistant CLI found on PATH.", file=sys.stderr)
        return 2
    argv_cmd = [*command, prompt]
    with log_path.open("a", encoding="utf-8") as log:
        log.write(f"{stamp} running: {argv_cmd[0]}\n")
    completed = subprocess.run(argv_cmd, cwd=str(root), check=False)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
