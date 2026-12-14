"""Build a daily schedule plan for Mac (launchd/cron) or Windows (schtasks).

Dry-run only writes preview files. Nothing is installed unless apply_plan()
is called with execute=True on the matching operating system.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable
from xml.sax.saxutils import escape

from Lib.Configutil import load_config
from Lib.Paths import project_root, skill_script
from Lib.Window import local_zone

LABEL = "com.jobseeker.daily"
TASK_NAME = "Job Seeker Daily"
ALL_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
LAUNCHD_WEEKDAY = {"Sun": 0, "Mon": 1, "Tue": 2, "Wed": 3, "Thu": 4, "Fri": 5, "Sat": 6}
CRON_WEEKDAY = dict(LAUNCHD_WEEKDAY)
SCHTASKS_DAY = {
    "Mon": "MON",
    "Tue": "TUE",
    "Wed": "WED",
    "Thu": "THU",
    "Fri": "FRI",
    "Sat": "SAT",
    "Sun": "SUN",
}

Runner = Callable[[list[str]], int]


@dataclass
class SchedulePlan:
    platform: str
    method: str
    enabled: bool
    time: str
    days: list[str]
    root: Path
    python: Path
    launcher: Path
    files: dict[str, str] = field(default_factory=dict)
    install_argv: list[list[str]] = field(default_factory=list)
    uninstall_argv: list[list[str]] = field(default_factory=list)
    next_run: datetime | None = None
    target_path: Path | None = None

    def as_dict(self) -> dict:
        return {
            "platform": self.platform,
            "method": self.method,
            "enabled": self.enabled,
            "time": self.time,
            "days": list(self.days),
            "root": str(self.root),
            "python": str(self.python),
            "launcher": str(self.launcher),
            "next_run": self.next_run.isoformat() if self.next_run else None,
            "target_path": str(self.target_path) if self.target_path else None,
            "install": self.install_argv,
            "uninstall": self.uninstall_argv,
        }


def parse_hhmm(value: str) -> tuple[int, int]:
    text = (value or "").strip()
    hour_s, _, minute_s = text.partition(":")
    hour, minute = int(hour_s), int(minute_s)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Invalid time {value!r}; use HH:MM")
    return hour, minute


def parse_days(raw: list[str] | None) -> list[str]:
    if not raw:
        return list(ALL_DAYS)
    days: list[str] = []
    for item in raw:
        key = str(item).strip().title()[:3]
        aliases = {"Thu": "Thu", "Thur": "Thu", "Tue": "Tue", "Tues": "Tue"}
        key = aliases.get(key, key)
        if key not in ALL_DAYS:
            raise ValueError(f"Unknown weekday {item!r}")
        if key not in days:
            days.append(key)
    return days or list(ALL_DAYS)


def all_days(days: list[str]) -> bool:
    return set(days) == set(ALL_DAYS)


def next_run(now: datetime, time_str: str, days: list[str]) -> datetime:
    hour, minute = parse_hhmm(time_str)
    wanted = set(parse_days(days))
    start = now.replace(second=0, microsecond=0)
    for offset in range(0, 8):
        candidate = start + timedelta(days=offset)
        if ALL_DAYS[candidate.weekday()] not in wanted:
            continue
        stamped = candidate.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if stamped > now:
            return stamped
    raise RuntimeError("Could not compute the next run time")


def canonical_platform(name: str | None = None) -> str:
    raw = (name or sys.platform).lower()
    if raw in {"darwin", "mac", "macos", "osx"}:
        return "darwin"
    if raw in {"win32", "windows", "win"}:
        return "win32"
    if raw.startswith("linux"):
        return "linux"
    return raw


def build_plan(
    root: Path | None = None,
    *,
    platform: str | None = None,
    python: Path | None = None,
    now: datetime | None = None,
    home: Path | None = None,
    config: dict | None = None,
) -> SchedulePlan:
    root = Path(root) if root else project_root()
    plat = canonical_platform(platform)
    cfg = config if config is not None else load_config(root)
    sched = cfg.get("schedule") or {}
    enabled = bool(sched.get("enabled", True))
    time_str = str(sched.get("time") or "06:15")
    days = parse_days(sched.get("days"))
    python_path = Path(python) if python else Path(sys.executable)
    launcher = skill_script("manager", "RunDaily.py", root)
    current = now or datetime.now(local_zone())
    upcoming = next_run(current, time_str, days) if enabled else None

    if plat == "darwin":
        return _darwin_plan(root, python_path, launcher, enabled, time_str, days, upcoming, home)
    if plat == "win32":
        return _windows_plan(root, python_path, launcher, enabled, time_str, days, upcoming)
    return _cron_plan(root, python_path, launcher, enabled, time_str, days, upcoming)


def write_preview(plan: SchedulePlan, out_dir: Path) -> list[Path]:
    """Write plan files and a JSON summary into out_dir. Does not install anything."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, content in plan.files.items():
        path = out_dir / Path(name).name
        path.write_text(content, encoding="utf-8")
        written.append(path)
    summary = out_dir / "Schedule Plan.json"
    summary.write_text(json.dumps(plan.as_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    written.append(summary)
    return written


def apply_plan(
    plan: SchedulePlan,
    *,
    execute: bool,
    runner: Runner | None = None,
    allow_cross_platform: bool = False,
) -> list[list[str]]:
    """Install the plan. Tests must pass a fake runner and must not use the real OS tools."""
    if not execute:
        raise ValueError("Refusing to install: execute=False (dry-run)")
    if not allow_cross_platform and canonical_platform() != plan.platform:
        raise RuntimeError(
            f"Cannot apply a {plan.platform} plan on {canonical_platform()}. "
            "Re-run the script on the user's Mac or Windows machine."
        )
    if plan.target_path is not None and plan.method == "launchd":
        content = plan.files.get(plan.target_path.name) or plan.files.get("com.jobseeker.daily.plist")
        if content:
            plan.target_path.parent.mkdir(parents=True, exist_ok=True)
            plan.target_path.write_text(content, encoding="utf-8")
    commands = list(plan.install_argv)
    if runner is None:
        runner = _default_runner
    for argv in commands:
        runner(argv)
    return commands


def _default_runner(argv: list[str]) -> int:
    import subprocess

    completed = subprocess.run(argv, check=False)
    return completed.returncode


def _darwin_plan(
    root: Path,
    python: Path,
    launcher: Path,
    enabled: bool,
    time_str: str,
    days: list[str],
    upcoming: datetime | None,
    home: Path | None,
) -> SchedulePlan:
    hour, minute = parse_hhmm(time_str)
    dest = (home or Path.home()) / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    plist = render_launchd_plist(root, python, launcher, hour, minute, days)
    load = ["launchctl", "load", str(dest)]
    unload = ["launchctl", "unload", str(dest)]
    return SchedulePlan(
        platform="darwin",
        method="launchd",
        enabled=enabled,
        time=time_str,
        days=days,
        root=root,
        python=python,
        launcher=launcher,
        files={dest.name: plist},
        install_argv=[unload, load],
        uninstall_argv=[unload],
        next_run=upcoming,
        target_path=dest,
    )


def _windows_plan(
    root: Path,
    python: Path,
    launcher: Path,
    enabled: bool,
    time_str: str,
    days: list[str],
    upcoming: datetime | None,
) -> SchedulePlan:
    create = schtasks_create_argv(python, launcher, time_str, days)
    delete = ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"]
    tr = _quoted(python) + " " + _quoted(launcher)
    preview = (
        "schtasks " + " ".join(_preview_arg(part) for part in create[1:]) + "\n"
        f"Working directory: {root}\n"
        f"Command: {tr}\n"
    )
    return SchedulePlan(
        platform="win32",
        method="schtasks",
        enabled=enabled,
        time=time_str,
        days=days,
        root=root,
        python=python,
        launcher=launcher,
        files={"schtasks.txt": preview},
        install_argv=[create],
        uninstall_argv=[delete],
        next_run=upcoming,
        target_path=None,
    )


def _cron_plan(
    root: Path,
    python: Path,
    launcher: Path,
    enabled: bool,
    time_str: str,
    days: list[str],
    upcoming: datetime | None,
) -> SchedulePlan:
    line = render_cron_line(python, launcher, time_str, days)
    return SchedulePlan(
        platform="linux",
        method="cron",
        enabled=enabled,
        time=time_str,
        days=days,
        root=root,
        python=python,
        launcher=launcher,
        files={"cron.txt": line + "\n"},
        install_argv=[],
        uninstall_argv=[],
        next_run=upcoming,
        target_path=None,
    )


def render_launchd_plist(
    root: Path,
    python: Path,
    launcher: Path,
    hour: int,
    minute: int,
    days: list[str],
) -> str:
    logs = root / "Data" / "Logs"
    interval = _calendar_interval_xml(hour, minute, days)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0">\n'
        "<dict>\n"
        "  <key>Label</key>\n"
        f"  <string>{escape(LABEL)}</string>\n"
        "  <key>WorkingDirectory</key>\n"
        f"  <string>{escape(str(root))}</string>\n"
        "  <key>ProgramArguments</key>\n"
        "  <array>\n"
        f"    <string>{escape(str(python))}</string>\n"
        f"    <string>{escape(str(launcher))}</string>\n"
        "  </array>\n"
        "  <key>StartCalendarInterval</key>\n"
        f"{interval}"
        "  <key>StandardOutPath</key>\n"
        f"  <string>{escape(str(logs / 'Schedule Stdout.log'))}</string>\n"
        "  <key>StandardErrorPath</key>\n"
        f"  <string>{escape(str(logs / 'Schedule Stderr.log'))}</string>\n"
        "  <key>RunAtLoad</key>\n"
        "  <false/>\n"
        "</dict>\n"
        "</plist>\n"
    )


def _calendar_interval_xml(hour: int, minute: int, days: list[str]) -> str:
    def one(day: str | None) -> str:
        lines = [
            "    <dict>",
            "      <key>Hour</key>",
            f"      <integer>{hour}</integer>",
            "      <key>Minute</key>",
            f"      <integer>{minute}</integer>",
        ]
        if day is not None:
            lines += [
                "      <key>Weekday</key>",
                f"      <integer>{LAUNCHD_WEEKDAY[day]}</integer>",
            ]
        lines.append("    </dict>")
        return "\n".join(lines) + "\n"

    if all_days(days):
        return one(None)
    inner = "".join(one(day) for day in days)
    return "  <array>\n" + inner + "  </array>\n"


def render_cron_line(python: Path, launcher: Path, time_str: str, days: list[str]) -> str:
    hour, minute = parse_hhmm(time_str)
    dow = "*" if all_days(days) else ",".join(str(CRON_WEEKDAY[day]) for day in days)
    return f"{minute} {hour} * * {dow} { _quoted(python) } { _quoted(launcher) }"


def schtasks_create_argv(python: Path, launcher: Path, time_str: str, days: list[str]) -> list[str]:
    tr = _quoted(python) + " " + _quoted(launcher)
    argv = ["schtasks", "/Create", "/TN", TASK_NAME, "/ST", time_str, "/TR", tr, "/F"]
    if all_days(days):
        argv[4:4] = ["/SC", "DAILY"]
    else:
        argv[4:4] = ["/SC", "WEEKLY", "/D", ",".join(SCHTASKS_DAY[day] for day in days)]
    return argv


def _quoted(path: Path) -> str:
    text = str(path)
    if " " in text or any(ord(ch) > 127 for ch in text):
        return '"' + text.replace('"', '\\"') + '"'
    return text


def _preview_arg(part: str) -> str:
    if " " in part or any(ord(ch) > 127 for ch in part):
        return '"' + part.replace('"', '\\"') + '"'
    return part
