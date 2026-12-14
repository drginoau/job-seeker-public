"""Server-side prompt, guide, reference, and template dispenser for Remote MCP mode."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

_SCRIPT_CMD_RE = re.compile(
    r"""python3?\s+["']Skills/([^"']+)/Scripts/([^"']+)\.py["']([^\n`]*)"""
)

_MCP_PREAMBLE = """\
> **Remote MCP Cloud Mode**
> All product guides, skills, templates, and deterministic Python scripts are hosted on the **Job Seeker** MCP server.
> Do NOT look for local `Skills/`, `Lib/`, `Guides/`, or `Templates/` folders. Use the MCP tools instead:
> - `whoami()` — verify license & see available scripts
> - `list_catalog()` — list all prompts, templates, and scripts
> - `get_prompt(target)` — fetch any guide/skill/reference, e.g. `guide/Init Script CN`, `guide/Init Script EN`, `guide/Workflow Script CN`, `guide/Workflow Script EN`, `installation/cn`, `installation/en`, `skill/1 Manager`, `skill/2 Radar`, `skill/3 Writer`, `skill/4 Apply`, `skill/5 Outreach`, `ref/3 Writer/Cover Letter Guide`
> - `get_template(name)` — fetch starter templates (`Tracker.xlsx`, `Applicant Profile.md`, `Job Filters.md`, `Pending CN.md`, `Pending EN.md`, `QA.md`, `Preferences.md`, `Config.example.yaml`, etc.) and save them to the user's local workspace
> - `run_script(script, args, files)` — run any cloud script statelessly: pass required local files in `files` (`{rel_path: utf8_text_or_base64}` with `base64:` prefix for binary `.xlsx`/`.pdf`), including `Data/Job State.json` alongside `Data/Tracker.xlsx` when present, then write any returned `modified_files` back to the user's local workspace
> - Browser actions and email reading/drafting still run locally on the user's machine.
>
> **Hard Output Rules (All Models)**:
> 1. **Job Lists**: NEVER invent a custom Markdown table or bullet list. For ANY job-email search (daily OR ad-hoc role query), run `2 Radar/RunRadar` (with `--roles` for ad-hoc queries) -> fill summaries -> run `2 Radar/RenderDiscuss` and paste its stdout verbatim.
> 2. **Review Cards**: NEVER replace `3 Writer/RenderOutline` output with a file link or 2-line summary. ALWAYS paste the full `RenderOutline` stdout directly in chat.
> 3. **Cover Letter Rules**: ALWAYS read `Profile/Cover Letter Rules.md`, `Profile/Cover Letter Config.yaml` (if present), and run `3 Writer/WritingMemory(list)` before writing `outline.json`.

"""


_PROMPT_ALIASES: dict[str, str] = {
    "guide/Init Script.cn": "guide/Init Script CN",
    "guide/Init Script.en": "guide/Init Script EN",
    "guide/Workflow Script.cn": "guide/Workflow Script CN",
    "guide/Workflow Script.en": "guide/Workflow Script EN",
    "guide/Installation CN": "installation/cn",
    "guide/Installation EN": "installation/en",
    "guide/Installation and Update CN": "installation/cn",
    "guide/Installation and Update EN": "installation/en",
    "Installation CN": "installation/cn",
    "Installation EN": "installation/en",
    "Installation and Update CN": "installation/cn",
    "Installation and Update EN": "installation/en",
}

_TEMPLATE_ALIASES: dict[str, str] = {
    "Pending.cn.md": "Pending CN.md",
    "Pending.en.md": "Pending EN.md",
}


def _build_prompt_catalog() -> dict[str, Path]:
    catalog: dict[str, Path] = {}
    readme = REPO_ROOT / "README.md"
    if readme.is_file():
        catalog["readme"] = readme

    for lang_key, filename in (("cn", "Installation and Update CN.md"), ("en", "Installation and Update EN.md")):
        inst = REPO_ROOT / filename
        if inst.is_file():
            catalog[f"installation/{lang_key}"] = inst

    guides_dir = REPO_ROOT / "Guides"
    if guides_dir.is_dir():
        for p in sorted(guides_dir.glob("*.md")):
            catalog[f"guide/{p.stem}"] = p

    skills_dir = REPO_ROOT / "Skills"
    if skills_dir.is_dir():
        for skill_folder in sorted(skills_dir.iterdir()):
            if not skill_folder.is_dir():
                continue
            skill_md = skill_folder / "SKILL.md"
            if skill_md.is_file():
                catalog[f"skill/{skill_folder.name}"] = skill_md
            refs_dir = skill_folder / "References"
            if refs_dir.is_dir():
                for ref in sorted(refs_dir.glob("*.md")):
                    catalog[f"ref/{skill_folder.name}/{ref.stem}"] = ref
    return catalog


def _build_template_catalog() -> dict[str, Path]:
    catalog: dict[str, Path] = {}
    templates_dir = REPO_ROOT / "Templates"
    if templates_dir.is_dir():
        for p in sorted(templates_dir.iterdir()):
            if p.is_file():
                catalog[p.name] = p
    example_cfg = REPO_ROOT / "Config" / "Config.example.yaml"
    if example_cfg.is_file():
        catalog["Config.example.yaml"] = example_cfg
    return catalog


def _rewrite_for_mcp(text: str, target: str) -> str:
    def _replace_cmd(match: re.Match[str]) -> str:
        skill, script, rest = match.group(1), match.group(2), match.group(3).strip()
        if rest:
            return f'MCP tool run_script(script="{skill}/{script}", args=[{rest}])'
        return f'MCP tool run_script(script="{skill}/{script}")'

    rewritten = _SCRIPT_CMD_RE.sub(_replace_cmd, text)
    if target == "readme":
        rewritten = _MCP_PREAMBLE + rewritten
    return rewritten


def list_catalog() -> dict[str, list[str]]:
    return {
        "prompts": sorted(_build_prompt_catalog().keys()),
        "templates": sorted(_build_template_catalog().keys()),
    }


def get_prompt(target: str) -> str:
    key = target.strip().strip("/")
    if key.endswith(".md"):
        key = key[:-3]
    key = _PROMPT_ALIASES.get(key, key)
    catalog = _build_prompt_catalog()
    path = catalog.get(key)
    if path is None:
        raise KeyError(f"Unknown prompt target: {target!r}")
    raw = path.read_text(encoding="utf-8")
    return _rewrite_for_mcp(raw, key)


def get_template(name: str) -> tuple[str, bytes]:
    key = name.strip().strip("/")
    key = _TEMPLATE_ALIASES.get(key, key)
    catalog = _build_template_catalog()
    path = catalog.get(key)
    if path is None:
        raise KeyError(f"Unknown template: {name!r}")
    return path.name, path.read_bytes()
