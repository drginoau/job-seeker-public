from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIXTURES = Path(__file__).resolve().parent / "Fixtures"
TEMPLATE = ROOT / "Templates" / "Tracker.xlsx"


def copy_tracker(dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / "Tracker.xlsx"
    shutil.copy2(TEMPLATE, path)
    from Lib.Tracker import ensure_schema

    ensure_schema(path)
    return path
