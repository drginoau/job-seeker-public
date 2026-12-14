"""Cross-platform shortcuts for output files (Tracker, Cover Letters, Outreach)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from Lib.Configutil import language_code, load_config
from Lib.Paths import (
    config_path,
    cover_letter_dir,
    outreach_dir,
    project_root,
    tracker_path,
)


def _ps_quote(value: str) -> str:
    return value.replace("'", "''")


def create_shortcut(target: Path, dest_dir: Path, name: str = "Job Seeker Tracker.xlsx") -> Path:
    """Create a symlink (macOS/Linux) or .lnk shortcut (Windows) pointing to a file or directory."""
    target = target.expanduser().resolve()
    if not target.exists():
        raise FileNotFoundError(f"Shortcut target not found: {target}")
    dest_dir = dest_dir.expanduser().resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    if sys.platform == "win32":
        stem = name[:-5] if name.lower().endswith(".xlsx") else name
        link_path = dest_dir / f"{stem}.lnk"
        workdir = target.parent if target.is_file() else target
        ps_cmd = (
            "$ws = New-Object -ComObject WScript.Shell; "
            f"$s = $ws.CreateShortcut('{_ps_quote(str(link_path))}'); "
            f"$s.TargetPath = '{_ps_quote(str(target))}'; "
            f"$s.WorkingDirectory = '{_ps_quote(str(workdir))}'; "
            "$s.Save()"
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or "Failed to create Windows shortcut")
        return link_path

    link_path = dest_dir / name
    if link_path.is_symlink() or link_path.exists():
        if link_path.is_dir() and not link_path.is_symlink():
            raise IsADirectoryError(f"Cannot overwrite non-symlink directory: {link_path}")
        link_path.unlink()
    os.symlink(target, link_path)
    return link_path


def _save_shortcut_dir_to_config(root: Path, dest_dir: Path) -> None:
    cfg_path = config_path(root)
    if not cfg_path.is_file():
        return
    text = cfg_path.read_text(encoding="utf-8")
    escaped = dest_dir.as_posix().replace("\\", "\\\\").replace('"', '\\"')
    new_line = f'shortcut_dir: "{escaped}"'
    pattern = re.compile(r"^shortcut_dir\s*:.*$", re.MULTILINE)
    if pattern.search(text):
        updated = pattern.sub(new_line, text, count=1)
    else:
        sep = "" if not text or text.endswith("\n") else "\n"
        updated = f"{text}{sep}{new_line}\n"
    cfg_path.write_text(updated, encoding="utf-8")


def create_output_shortcuts(
    root: Path | None = None,
    dest_dir: Path | None = None,
    *,
    include_outreach: bool | None = None,
    save_config: bool = True,
) -> dict[str, Any]:
    """Create unified output shortcuts in dest_dir and optionally persist shortcut_dir."""
    base = (root or project_root()).resolve()
    dest = (dest_dir or (Path.home() / "Desktop")).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)

    tracker = tracker_path(base)
    if not tracker.is_file():
        template_tracker = base / "Templates" / "Tracker.xlsx"
        if template_tracker.is_file():
            tracker.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(template_tracker, tracker)

    cl_dir = cover_letter_dir(base)
    cl_dir.mkdir(parents=True, exist_ok=True)

    if include_outreach is None:
        cfg = load_config(base)
        include_outreach = bool(cfg.get("outreach_enabled", False))

    entries: list[tuple[str, Path]] = []
    if tracker.is_file():
        entries.append(("Job Seeker Tracker.xlsx", tracker))
    entries.append(("Job Seeker Cover Letters", cl_dir))

    if include_outreach:
        out_dir = outreach_dir(base)
        out_dir.mkdir(parents=True, exist_ok=True)
        entries.append(("Job Seeker Outreach", out_dir))

    created: list[dict[str, str]] = []
    for name, target in entries:
        link = create_shortcut(target, dest, name=name)
        created.append({
            "name": link.name,
            "target": target.as_posix(),
            "shortcut": link.as_posix(),
        })

    if save_config:
        _save_shortcut_dir_to_config(base, dest)

    return {
        "ok": True,
        "dest_dir": dest.as_posix(),
        "shortcuts": created,
    }


def format_shortcut_ask(language: str = "zh") -> str:
    if language_code(language) == "zh":
        return (
            "你的所有输出文件（进度表 `Data/Tracker.xlsx`、定制简历与 Cover Letter `Data/Cover Letter/`）"
            "都保存在项目里。为了方便你随时打开，需要我帮你把统一入口快捷方式放到**桌面**吗？"
            "如果你想放到其他文件夹，直接把路径发我即可；不需要就说「不用」。"
        )
    return (
        "All your generated outputs (master tracker `Data/Tracker.xlsx`, tailored CVs & cover letters "
        "`Data/Cover Letter/`) live inside the project folder. Would you like me to create unified "
        "shortcuts to them on your **Desktop**? If you prefer another folder, send me the path; "
        "otherwise say \"no thanks\"."
    )


def format_shortcut_created(
    dest_dir: Path | str,
    shortcuts: list[dict[str, str]],
    language: str = "zh",
) -> str:
    dest_text = Path(dest_dir).as_posix() if isinstance(dest_dir, Path) else str(dest_dir)
    names = "、".join(item["name"] for item in shortcuts) if language_code(language) == "zh" else ", ".join(item["name"] for item in shortcuts)
    if language_code(language) == "zh":
        return f"已在 `{dest_text}` 创建输出快捷方式：{names}。以后新生成的简历和 Cover Letter 都会直接出现在对应文件夹里。"
    return f"Created output shortcuts in `{dest_text}`: {names}. Newly generated CVs and cover letters will appear inside those folders automatically."


def format_shortcut_skipped(language: str = "zh") -> str:
    if language_code(language) == "zh":
        return "好的，暂不创建快捷方式。以后随时告诉我「创建输出快捷方式」和目标文件夹即可。"
    return "Got it—skipping shortcuts for now. Just say \"create output shortcuts\" with a folder anytime."
