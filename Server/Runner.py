"""Stateless sandbox runner for Skills/*/Scripts/*.py invoked via Remote MCP."""

from __future__ import annotations

import base64
import hashlib
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

_BLOCKED_SCRIPTS = {
    "1 Manager/RunDaily",
    "1 Manager/SetupSchedule",
    "1 Manager/CreateTrackerShortcut",
    "1 Manager/CreateOutputShortcuts",
}

_BINARY_EXTS = {".xlsx", ".pdf", ".png", ".jpg", ".jpeg", ".zip", ".docx"}
MAX_FILES = 500
MAX_TOTAL_BYTES = 20 * 1024 * 1024  # 20 MB
EXEC_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class RunResult:
    exit_code: int
    stdout: str
    stderr: str
    modified_files: dict[str, str]  # rel_path -> UTF-8 text or "base64:<b64>"
    deleted: list[str]


def build_script_allowlist() -> dict[str, Path]:
    allowed: dict[str, Path] = {}
    skills_dir = REPO_ROOT / "Skills"
    if not skills_dir.is_dir():
        return allowed
    for script in sorted(skills_dir.glob("*/Scripts/*.py")):
        skill_name = script.parents[1].name
        key = f"{skill_name}/{script.stem}"
        if key not in _BLOCKED_SCRIPTS:
            allowed[key] = script
    return allowed


def _decode_file_value(rel_path: str, value: str) -> bytes:
    if value.startswith("base64:"):
        return base64.b64decode(value[7:])
    if Path(rel_path).suffix.lower() in _BINARY_EXTS:
        return base64.b64decode(value)
    return value.encode("utf-8")


def _encode_file_value(rel_path: str, raw: bytes) -> str:
    if Path(rel_path).suffix.lower() in _BINARY_EXTS:
        return "base64:" + base64.b64encode(raw).decode("ascii")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return "base64:" + base64.b64encode(raw).decode("ascii")


def _snapshot_hashes(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def _sanitize_output(text: str, tmp_root: Path) -> str:
    if not text:
        return text
    resolved = str(tmp_root.resolve())
    raw = str(tmp_root)
    out = text.replace(resolved + os.sep, "").replace(resolved, ".")
    if raw != resolved:
        out = out.replace(raw + os.sep, "").replace(raw, ".")
    return out


def run_script_from_files(
    script_key: str,
    args: list[str] | None = None,
    files: dict[str, str] | None = None,
) -> RunResult:
    key = script_key.strip().strip("/")
    if key.endswith(".py"):
        key = key[:-3]

    allowlist = build_script_allowlist()
    script_path = allowlist.get(key)
    if script_path is None:
        raise KeyError(f"Unknown or disallowed script: {script_key!r}")

    input_files = files or {}
    if len(input_files) > MAX_FILES:
        raise ValueError(f"Too many input files (max {MAX_FILES}).")

    with tempfile.TemporaryDirectory(prefix="jobseeker_") as tmp:
        tmp_root = Path(tmp)
        tmp_resolved = tmp_root.resolve()
        total_bytes = 0

        for rel, content in input_files.items():
            target = (tmp_root / rel).resolve()
            try:
                target.relative_to(tmp_resolved)
            except ValueError as exc:
                raise ValueError(f"Unsafe file path: {rel!r}") from exc
            raw = _decode_file_value(rel, content)
            total_bytes += len(raw)
            if total_bytes > MAX_TOTAL_BYTES:
                raise ValueError("Input files exceed 20 MB limit.")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)

        before = _snapshot_hashes(tmp_root)

        env = os.environ.copy()
        env["JOB_SEEKER_ROOT"] = str(tmp_resolved)
        env["PYTHONPATH"] = str(REPO_ROOT.resolve())
        env["PYTHONUTF8"] = "1"

        completed = subprocess.run(
            [sys.executable, str(script_path), *(args or [])],
            cwd=str(tmp_root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=EXEC_TIMEOUT_SECONDS,
            check=False,
        )

        after = _snapshot_hashes(tmp_root)
        modified: dict[str, str] = {}
        for rel, digest in after.items():
            if before.get(rel) != digest:
                modified[rel] = _encode_file_value(rel, (tmp_root / rel).read_bytes())

        deleted = sorted(rel for rel in before if rel not in after)

        return RunResult(
            exit_code=completed.returncode,
            stdout=_sanitize_output(completed.stdout, tmp_root),
            stderr=_sanitize_output(completed.stderr, tmp_root),
            modified_files=modified,
            deleted=deleted,
        )
