"""Load Config.yaml. Prefer PyYAML; fall back to a small subset parser."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def load_yaml(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        if not isinstance(data, dict):
            raise ValueError(f"{path} did not contain a mapping")
        return data
    except ImportError:
        return _simple_yaml(text)


def load_config(root: Path | None = None) -> dict[str, Any]:
    from Lib.Paths import config_path, project_root

    path = config_path(root or project_root())
    if not path.is_file():
        return {}
    return load_yaml(path)


def _simple_yaml(text: str) -> dict[str, Any]:
    """Parse the flat-and-one-level-nested subset used by Config.yaml."""
    data: dict[str, Any] = {}
    current: str | None = None
    multiline_key: str | None = None
    multiline_lines: list[str] = []

    def flush_multiline() -> None:
        nonlocal multiline_key, multiline_lines
        if multiline_key is not None:
            data[multiline_key] = "\n".join(multiline_lines).rstrip()
            multiline_key = None
            multiline_lines = []

    for raw in text.splitlines():
        if multiline_key is not None:
            if raw.startswith("  ") or raw.startswith("\t") or raw == "":
                multiline_lines.append(raw[2:] if raw.startswith("  ") else raw)
                continue
            flush_multiline()
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if current and (raw.startswith("  - ") or raw.startswith("\t- ")):
            data.setdefault(current, [])
            if not isinstance(data[current], list):
                data[current] = []
            data[current].append(_scalar(stripped[2:].strip()))
            continue
        if current and (raw.startswith("  ") or raw.startswith("\t")) and ":" in stripped:
            key, _, value = stripped.partition(":")
            nest = data.setdefault(current, {})
            if not isinstance(nest, dict):
                nest = {}
                data[current] = nest
            nest[key.strip()] = _scalar(value.strip())
            continue
        if ":" in stripped and not raw.startswith(" "):
            current = None
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip()
            if value in {"|", ">"}:
                multiline_key = key
                multiline_lines = []
                continue
            if value == "":
                current = key
                data[key] = []
                continue
            data[key] = _scalar(value)
    flush_multiline()
    return data


def _scalar(value: str) -> Any:
    if value.startswith(("'", '"')) and value.endswith(value[0]) and len(value) >= 2:
        return value[1:-1]
    lowered = value.lower()
    if lowered in {"true", "yes"}:
        return True
    if lowered in {"false", "no"}:
        return False
    if lowered in {"null", "~", ""}:
        return ""
    try:
        return int(value)
    except ValueError:
        pass
    return value


def language_code(language: str | None) -> str:
    text = (language or "zh").strip().lower()
    return "zh" if text.startswith("zh") else "en"


def config_language(root: Path | None = None, override: str | None = None) -> str:
    if override is not None and str(override).strip():
        return language_code(override)
    from Lib.Paths import project_root

    cfg = load_config(root or project_root())
    return language_code(str(cfg.get("language") or "zh"))

