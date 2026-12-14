"""Map the remaining bilingual docs to the product language. After init, load only one side."""

from __future__ import annotations

from pathlib import Path

from Lib.Configutil import config_language, language_code
from Lib.Paths import project_root

# Only init wording and the pending-list starter are language-specific.
# Other guides and templates are English; the assistant explains them in the
# user's language. Live user files keep fixed names and are filled at init.
DOCS: dict[str, dict[str, str]] = {
    "Init Script": {
        "zh": "Guides/Init Script CN.md",
        "en": "Guides/Init Script EN.md",
    },
    "Workflow Script": {
        "zh": "Guides/Workflow Script CN.md",
        "en": "Guides/Workflow Script EN.md",
    },
    "Pending Template": {
        "zh": "Templates/Pending CN.md",
        "en": "Templates/Pending EN.md",
    },
    "Installation": {
        "zh": "Installation and Update CN.md",
        "en": "Installation and Update EN.md",
    },
}

# English-only starters copied into live paths at init. Not a cn/en pair.
ENGLISH_ONLY_STARTERS = {
    "Applicant Profile": "Templates/Applicant Profile.md",
    "Job Filters": "Templates/Job Filters.md",
    "qa": "Templates/QA.md",
    "preferences": "Templates/Preferences.md",
}


def doc_path(key: str, language: str | None = None, root: Path | None = None) -> Path:
    lang = language_code(language) if language else config_language(root)
    if key not in DOCS:
        raise KeyError(f"Unknown doc key: {key!r}")
    rel = DOCS[key][lang]
    return (root or project_root()) / rel


def doc_pairs() -> list[tuple[str, str, str]]:
    """Return (key, zh_relative_path, en_relative_path) for every mapped doc."""
    return [(key, paths["zh"], paths["en"]) for key, paths in DOCS.items()]
