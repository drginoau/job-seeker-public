"""Validate a Cover Letter review JSON and render the fixed two-part preview."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from Lib.Configutil import language_code
from Lib.CV import CVError, apply_cv_choices, load_cv, render_cv_preview
from Lib.Textutil import sentence_count

REQUIRED_TOP = ("company", "job_title")
_AT_LAST_COMPANY = re.compile(r"^at my last company\b", re.I)
_JD_NOTE_RE = re.compile(r"(已满足|\(met\)|\bmet\b|（[^）]*）|\([^)]*\))", re.I)

MIN_REQUIREMENTS = 1
MAX_REQUIREMENTS = 6
MAX_REQUIREMENT_WORDS = 20
MAX_REQUIREMENT_CJK = 40
MAX_NAME_WORDS = 12
MAX_BULLET_WORDS = 150
MAX_BULLET_CJK = 300
MIN_BULLET_SENTENCES = 3
MAX_BULLET_SENTENCES = 4


class OutlineError(ValueError):
    """The review JSON is missing fields or breaks a hard rule."""


def load_outline(source: Path | str | dict[str, Any]) -> dict[str, Any]:
    if isinstance(source, dict):
        data = dict(source)
    else:
        path = Path(source)
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise OutlineError("Outline JSON must be an object")
    return normalize_outline(data)


def normalize_outline(data: dict[str, Any]) -> dict[str, Any]:
    out = dict(data)
    if not out.get("job_title") and out.get("title"):
        out["job_title"] = out["title"]
    out["company"] = str(out.get("company") or "").strip()
    out["job_title"] = str(out.get("job_title") or "").strip()
    raw_jd = out.get("job_description")
    if raw_jd is not None:
        if not isinstance(raw_jd, dict):
            raise OutlineError("job_description must be an object with hard, role, and general lists")
        jd_clean: dict[str, list[str]] = {}
        for part in ("hard", "role", "general"):
            items = raw_jd.get(part) or []
            if isinstance(items, str):
                items = [items]
            if not isinstance(items, list):
                raise OutlineError(f"job_description.{part} must be a list of short phrases")
            jd_clean[part] = [str(item).strip() for item in items if str(item).strip()]
        out["job_description"] = jd_clean
    raw_reqs = out.get("requirements") or out.get("abilities") or out.get("ad_requirements") or []
    if isinstance(raw_reqs, str):
        raw_reqs = [raw_reqs]
    if not isinstance(raw_reqs, list):
        raise OutlineError("requirements must be a list of short phrases")
    out["requirements"] = [str(item).strip() for item in raw_reqs if str(item).strip()]
    if not out["requirements"] and isinstance(out.get("job_description"), dict):
        jd = out["job_description"]
        derived = (jd.get("role") or []) + (jd.get("hard") or []) + (jd.get("general") or [])
        out["requirements"] = derived[:MAX_REQUIREMENTS]
    skills = []
    for item in out.get("skills") or []:
        if isinstance(item, str):
            skills.append({"name": item.strip(), "bullet": "", "fixed": False})
        elif isinstance(item, dict):
            skills.append(
                {
                    "name": str(item.get("name") or item.get("skill") or "").strip(),
                    "bullet": str(item.get("bullet") or item.get("content") or "").strip(),
                    "fixed": bool(item.get("fixed", False)),
                }
            )
        else:
            raise OutlineError("Each skill must be an object with name and bullet")
    out["skills"] = skills
    strongest = out.get("strongest") or {}
    if isinstance(strongest, str):
        strongest = {"name": strongest, "bullet": ""}
    if not isinstance(strongest, dict):
        raise OutlineError("strongest must be an object with name and bullet")
    out["strongest"] = {
        "name": str(strongest.get("name") or strongest.get("skill") or "").strip(),
        "bullet": str(strongest.get("bullet") or strongest.get("content") or "").strip(),
        "fixed": bool(strongest.get("fixed", False)),
        "closing": str(strongest.get("closing") or "").strip(),
    }
    if out.get("contribute_sentence") is not None:
        out["contribute_sentence"] = str(out.get("contribute_sentence") or "").strip()
    elif out["strongest"]["closing"]:
        out["contribute_sentence"] = out["strongest"]["closing"]
    return out


def _norm_skill_key(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9\u4e00-\u9fff]+", (text or "").lower()))


def load_cover_letter_config(root: Path | None = None) -> dict[str, Any]:
    """Load Profile/Cover Letter Config.yaml when present; return safe empty defaults otherwise."""
    defaults: dict[str, Any] = {
        "sign_off_name": "",
        "paragraph_refs": False,
        "closing_rights_sentence": "",
        "require_custom_closing": False,
        "strongest_default": {"name": "", "bullet": ""},
        "fixed_skills": [],
    }
    if root is None:
        return defaults
    cfg_path = Path(root) / "Profile" / "Cover Letter Config.yaml"
    if not cfg_path.is_file():
        return defaults
    try:
        import yaml

        loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return defaults
    if not isinstance(loaded, dict):
        return defaults
    out = dict(defaults)
    out.update(loaded)
    return out


def hydrate_fixed_outline(
    data: dict[str, Any],
    *,
    root: Path | None = None,
    letter_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Populate fixed: true skill/strongest bullets from Cover Letter Config.yaml and Writing Bank.json."""
    out = normalize_outline(data)
    cfg = letter_config if letter_config is not None else load_cover_letter_config(root)

    bank: dict[str, Any] = {"skills": [], "strongest": [], "cv_summaries": []}
    if root is not None:
        from Lib.WritingMemory import load_bank

        bank = load_bank(Path(root))

    fixed_map: dict[str, dict[str, str]] = {}
    for entry in cfg.get("fixed_skills") or []:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        bullet = str(entry.get("bullet") or "").strip()
        if not name or not bullet:
            continue
        fixed_map[_norm_skill_key(name)] = {"name": name, "bullet": bullet}
        for alias in entry.get("aliases") or []:
            ak = _norm_skill_key(str(alias))
            if ak:
                fixed_map[ak] = {"name": name, "bullet": bullet}

    bank_skills: dict[str, str] = {}
    for entry in bank.get("skills") or []:
        if isinstance(entry, dict):
            k = _norm_skill_key(str(entry.get("name") or ""))
            b = str(entry.get("bullet") or "").strip()
            if k and b:
                bank_skills[k] = b

    for idx, skill in enumerate(out.get("skills") or [], start=1):
        if skill.get("fixed") and not skill.get("bullet"):
            sk = _norm_skill_key(skill.get("name") or "")
            if sk in fixed_map:
                skill["bullet"] = fixed_map[sk]["bullet"]
            elif sk in bank_skills:
                skill["bullet"] = bank_skills[sk]
            else:
                raise OutlineError(
                    f"Skill {idx} ({skill.get('name') or idx}) is marked fixed=true but has no bullet in Cover Letter Config.yaml or Writing Bank.json"
                )

    strongest = out.get("strongest") or {}
    if strongest.get("fixed"):
        sd = cfg.get("strongest_default") if isinstance(cfg.get("strongest_default"), dict) else {}
        if not strongest.get("name") and sd.get("name"):
            strongest["name"] = str(sd["name"]).strip()
        if not strongest.get("bullet"):
            if sd.get("bullet"):
                strongest["bullet"] = str(sd["bullet"]).strip()
            else:
                sk = _norm_skill_key(strongest.get("name") or "")
                for entry in bank.get("strongest") or []:
                    if isinstance(entry, dict) and entry.get("bullet"):
                        if not sk or _norm_skill_key(str(entry.get("name") or "")) == sk:
                            strongest["bullet"] = str(entry["bullet"]).strip()
                            break
        if not strongest.get("bullet"):
            raise OutlineError(
                "Strongest skill is marked fixed=true but has no bullet in Cover Letter Config.yaml or Writing Bank.json"
            )
    if strongest.get("closing") and not out.get("contribute_sentence"):
        out["contribute_sentence"] = strongest["closing"]
    return out


def starts_with_at_my_last_company(text: str) -> bool:
    return bool(_AT_LAST_COMPANY.match((text or "").strip()))


def _word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", text or ""))


def _cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text or ""))


def _check_line(text: str, label: str, *, max_words: int, max_cjk: int) -> str | None:
    raw = text or ""
    if raw.strip() == "":
        return f"{label} is missing"
    if "\n" in raw or "\r" in raw:
        return f"{label} must be a single line"
    stripped = raw.strip()
    if _cjk_count(stripped):
        compact = re.sub(r"\s+", "", stripped)
        if len(compact) > max_cjk:
            return f"{label} is longer than about {max_cjk} characters"
    if _word_count(stripped) > max_words:
        return f"{label} is longer than about {max_words} English words"
    return None


def _check_bullet(text: str, label: str) -> str | None:
    err = _check_line(text, label, max_words=MAX_BULLET_WORDS, max_cjk=MAX_BULLET_CJK)
    if err:
        return err
    count = sentence_count(text)
    if count < MIN_BULLET_SENTENCES or count > MAX_BULLET_SENTENCES:
        return f"{label} has {count} sentences; expected {MIN_BULLET_SENTENCES}–{MAX_BULLET_SENTENCES}"
    return None


def validate_outline(data: dict[str, Any]) -> dict[str, Any]:
    outline = normalize_outline(data)
    errors: list[str] = []
    for key in REQUIRED_TOP:
        if not outline.get(key):
            errors.append(f"Missing {key}")
    jd = outline.get("job_description")
    if jd is not None:
        total_jd = sum(len(jd.get(p) or []) for p in ("hard", "role", "general"))
        if total_jd == 0:
            errors.append("job_description must contain at least one item across hard, role, or general")
        for part in ("hard", "role", "general"):
            for index, item in enumerate(jd.get(part) or [], start=1):
                err = _check_line(
                    item,
                    f"job_description.{part}[{index}]",
                    max_words=MAX_REQUIREMENT_WORDS,
                    max_cjk=MAX_REQUIREMENT_CJK,
                )
                if err:
                    errors.append(err)
                elif _JD_NOTE_RE.search(item):
                    errors.append(
                        f"job_description.{part}[{index}] must be concise without parenthetical notes or status words"
                    )
    requirements = outline.get("requirements") or []
    if not (MIN_REQUIREMENTS <= len(requirements) <= MAX_REQUIREMENTS):
        errors.append(
            f"Expected {MIN_REQUIREMENTS}–{MAX_REQUIREMENTS} ad requirements, got {len(requirements)}"
        )
    for index, item in enumerate(requirements, start=1):
        err = _check_line(
            item,
            f"Requirement {index}",
            max_words=MAX_REQUIREMENT_WORDS,
            max_cjk=MAX_REQUIREMENT_CJK,
        )
        if err:
            errors.append(err)
    skills = outline.get("skills") or []
    if len(skills) != 3:
        errors.append(f"Expected exactly 3 skills, got {len(skills)}")
    for index, skill in enumerate(skills, start=1):
        err = _check_line(
            skill.get("name") or "",
            f"Skill {index} name",
            max_words=MAX_NAME_WORDS,
            max_cjk=40,
        )
        if err:
            errors.append(err)
        err = _check_bullet(skill.get("bullet") or "", f"Skill {index} bullet")
        if err:
            errors.append(err)
    strongest = outline.get("strongest") or {}
    err = _check_line(
        strongest.get("name") or "",
        "Strongest skill name",
        max_words=MAX_NAME_WORDS,
        max_cjk=40,
    )
    if err:
        errors.append(err)
    err = _check_bullet(strongest.get("bullet") or "", "Strongest skill bullet")
    if err:
        errors.append(err)
    elif starts_with_at_my_last_company(strongest.get("bullet") or ""):
        errors.append('The strongest skill bullet must not start with "At my last company"')
    if errors:
        raise OutlineError("Cannot render the outline:\n" + "\n".join(errors))
    return outline


def _render_jd_section(jd: dict[str, list[str]], lang: str) -> list[str]:
    if lang == "zh":
        labels = [
            ("hard", "第一部分：硬性要求"),
            ("role", "第二部分：岗位要求"),
            ("general", "第三部分：通用要求"),
        ]
        empty_note = "广告没有列出通用要求"
        blocks: list[str] = ["**一、JD 要点**"]
    else:
        labels = [
            ("hard", "Part 1: Hard Requirements"),
            ("role", "Part 2: Role Requirements"),
            ("general", "Part 3: General Requirements"),
        ]
        empty_note = "No general requirements listed in the ad"
        blocks = ["**1. JD Highlights**"]
    for key, title in labels:
        items = jd.get(key) or []
        part_lines = [title]
        if not items:
            part_lines.append(f"1. {empty_note}")
        else:
            for idx, item in enumerate(items, start=1):
                part_lines.append(f"{idx}. {item}")
        blocks.append("\n".join(part_lines))
    return blocks


def _format_warning_block(raw_warnings: Any, lang: str) -> str:
    if not raw_warnings:
        return ""
    if isinstance(raw_warnings, list):
        text = "；".join(str(w).strip() for w in raw_warnings if str(w).strip())
    else:
        text = str(raw_warnings).strip()
    if not text:
        return ""
    if lang == "zh":
        if "跳过" not in text:
            text = text.rstrip("。") + "。不投就说「跳过」。"
        return f"⚠️ {text}"
    if "skip" not in text.lower():
        text = text.rstrip(".") + '. Say "skip" if you don\'t want to apply.'
    return f"⚠️ {text}"


def render_outline(
    data: dict[str, Any] | Path | str,
    language: str | None = None,
    *,
    cv_data: dict[str, Any] | Path | str | None = None,
    banned_names: list[str] | None = None,
    jd_text: str | None = None,
    root: Path | None = None,
    letter_config: dict[str, Any] | None = None,
) -> str:
    raw = load_outline(data) if not isinstance(data, dict) else dict(data)
    lang = language_code(language or raw.get("language") or "zh")
    hydrated = hydrate_fixed_outline(raw, root=root, letter_config=letter_config)
    outline = validate_outline(hydrated)

    has_cv = outline.get("cv") is not None
    tailored_cv: dict[str, Any] | None = None
    if has_cv:
        if cv_data is None:
            raise OutlineError("outline includes 'cv' choices, but no master CV (Profile/CV.yaml) was provided")
        try:
            master = load_cv(cv_data)
            tailored_cv = apply_cv_choices(
                master,
                outline["cv"],
                banned_names=banned_names,
                jd_text=jd_text,
            )
        except CVError as exc:
            raise OutlineError(str(exc)) from exc

    lines: list[str] = []
    skipped_notice = str(outline.get("skipped_notice") or "").strip()
    if skipped_notice:
        lines.append(skipped_notice)

    job_no = str(outline.get("job_no") or "").strip()
    company = str(outline["company"]).strip()
    job_title = str(outline["job_title"]).strip()
    prefix = f"{job_no} " if job_no else ""
    if lang == "zh":
        lines.append(f"**{prefix}{company}：{job_title}**")
    else:
        lines.append(f"**{prefix}{company}: {job_title}**")

    warn_block = _format_warning_block(
        outline.get("warnings") or outline.get("screening_warnings"),
        lang,
    )
    if warn_block:
        lines.append(warn_block)

    if outline.get("job_description") is not None:
        lines.extend(_render_jd_section(outline["job_description"], lang))
    else:
        lines.append("What the ad asks for")
        for item in outline["requirements"]:
            lines.append(f"- {item}")

    if tailored_cv is not None:
        lines.append(render_cv_preview(tailored_cv, lang))

    if lang == "zh":
        lines.append("**三、Cover letter**")
        for idx, skill in enumerate(outline["skills"], start=1):
            body = "固定段落" if skill.get("fixed") else skill["bullet"]
            lines.append(f"Skill {idx} {skill['name']}：{body}")
        strongest = outline["strongest"]
        if strongest.get("fixed"):
            closing = str(strongest.get("closing") or "").strip()
            s_body = f"固定段落。结尾一句：{closing}" if closing else "固定段落"
        else:
            s_body = strongest["bullet"]
        lines.append(f"Strongest skill（{strongest['name']}）：{s_body}")
    else:
        lines.append("**3. Cover Letter**")
        for idx, skill in enumerate(outline["skills"], start=1):
            body = "Fixed paragraph" if skill.get("fixed") else skill["bullet"]
            lines.append(f"Skill {idx} {skill['name']}: {body}")
        strongest = outline["strongest"]
        if strongest.get("fixed"):
            closing = str(strongest.get("closing") or "").strip()
            s_body = f"Fixed paragraph. Closing sentence: {closing}" if closing else "Fixed paragraph"
        else:
            s_body = strongest["bullet"]
        lines.append(f"Strongest skill ({strongest['name']}): {s_body}")

    notes = outline.get("notes") or outline.get("application_notes") or []
    if isinstance(notes, str):
        notes = [notes]
    clean_notes = [str(n).strip() for n in notes if str(n).strip()]
    if clean_notes:
        note_header = "说明：" if lang == "zh" else "Notes:"
        lines.append("\n".join([note_header, *[f"- {n}" for n in clean_notes]]))

    if lang == "zh":
        lines.append("要改哪里直接告诉我，或回复定稿。")
    else:
        lines.append("Tell me what to change, or reply finalize.")
    return "\n\n".join(lines)
