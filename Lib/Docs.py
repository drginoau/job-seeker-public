"""Build a one-page Cover Letter PDF and check letter rules."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from Lib.Paths import adopt_filename, document_filename
from Lib.Textutil import sentence_count, short_company_name


class DocumentError(ValueError):
    """The CV or cover letter breaks a fixed rule."""

PLACEHOLDER_RE = re.compile(r"\[[A-Za-z][A-Za-z0-9 _/-]{0,40}\]")
TEMPLATE_NOTE_RE = re.compile(r"\(in Paragraph", re.I)

# Body paragraphs after dropping salutation / sign-off, in document order.
DEFAULT_WORD_RANGES = {
    1: (40, 130),
    2: (80, 400),
    3: (40, 220),
    4: (25, 100),
}
BULLET_SENTENCE_RANGE = (3, 4)

SALUTATION_RE = re.compile(r"^(dear\b.*|hi\b.*|hello\b.*)$", re.I)
SIGN_OFF_RE = re.compile(
    r"^(kind regards|yours sincerely|yours faithfully|best regards|regards|thank you|thanks)[,.]?$",
    re.I,
)
HEADER_RE = re.compile(r"^(re:|subject:|date:)", re.I)


@dataclass
class CheckResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)
    word_counts: list[int] = field(default_factory=list)
    page_count: int | None = None

    def as_dict(self) -> dict:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "paragraphs": list(self.paragraphs),
            "word_counts": list(self.word_counts),
            "page_count": self.page_count,
        }


def split_paragraphs(text: str) -> list[str]:
    """Return body paragraphs, ignoring address/date, salutation, and sign-off."""
    raw = [block.strip() for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n"))]
    raw = [block for block in raw if block]
    body: list[str] = []
    seen_dear = False
    for block in raw:
        first = block.splitlines()[0].strip()
        if HEADER_RE.match(first):
            continue
        if SALUTATION_RE.match(first):
            seen_dear = True
            continue
        if SIGN_OFF_RE.match(first):
            break
        # A trailing name after the sign-off is handled by the break above.
        # Drop a leading address / date block that comes before Dear.
        if not seen_dear and _looks_like_letterhead(block):
            continue
        body.append(block)
    return _merge_short_followons(body)


def _merge_short_followons(paragraphs: list[str]) -> list[str]:
    """Join a short follow-on sentence (e.g. P3 closing sentence) to the previous paragraph."""
    merged: list[str] = []
    for block in paragraphs:
        first = block.splitlines()[0].strip().lower()
        wc = word_count(block)
        has_bullets = bool(merged) and any(
            ln.lstrip().startswith(("- ", "• ")) for ln in merged[-1].splitlines()
        )
        short_followon = (
            merged
            and wc <= 60
            and not block.lstrip().startswith(("- ", "• "))
            and not first.startswith(
                ("in summary", "thank you", "i would welcome", "my relevant experience", "beyond these")
            )
            and (wc <= 20 or has_bullets)
        )
        if short_followon:
            merged[-1] = merged[-1] + chr(10) + chr(10) + block
        else:
            merged.append(block)
    return merged


def _looks_like_letterhead(block: str) -> bool:
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if not lines:
        return True
    if re.fullmatch(r"\d{1,2}\s+\w+\s+\d{4}", lines[0]):
        return True
    if lines[0].lower() in {"hiring manager", "the hiring manager"}:
        return True
    if len(lines) <= 6 and all(len(line) < 80 for line in lines) and not any("." in line and len(line) > 60 for line in lines):
        # Short address-like block with no long sentence.
        if any(ch.isdigit() for ch in block) or re.search(r"\b(street|st|road|rd|ave|drive|vic|nsw|qld)\b", block, re.I):
            return True
    return False


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", text))


def find_placeholders(text: str) -> list[str]:
    return sorted(set(PLACEHOLDER_RE.findall(text)))


def find_banned(text: str, banned_names: list[str]) -> list[str]:
    hits: list[str] = []
    for name in banned_names:
        name = name.strip()
        if not name:
            continue
        if re.search(rf"\b{re.escape(name)}\b", text, re.I):
            hits.append(name)
    return hits


def pdf_page_count(path: Path) -> int:
    data = path.read_bytes()
    # Count page objects, not the /Pages tree node.
    return len(re.findall(rb"/Type\s*/Page(?![sA-Za-z])", data))


def check_letter(
    text: str,
    banned_names: list[str] | None = None,
    pdf_path: Path | None = None,
    word_ranges: dict[int, tuple[int, int]] | None = None,
) -> CheckResult:
    ranges = word_ranges or DEFAULT_WORD_RANGES
    paragraphs = split_paragraphs(text)
    counts = [word_count(block) for block in paragraphs]
    errors: list[str] = []
    warnings: list[str] = []

    placeholders = find_placeholders(text)
    if placeholders:
        errors.append("Placeholders still present: " + ", ".join(placeholders))

    if TEMPLATE_NOTE_RE.search(text):
        errors.append('Template notes such as "(in Paragraph 2)" must not appear in the letter.')

    banned = find_banned(text, banned_names or [])
    if banned:
        errors.append(
            "Previous company name(s) must be written as 'at my last company', not named: "
            + ", ".join(banned)
        )

    if not paragraphs:
        errors.append("No body paragraphs found.")

    for index, count in enumerate(counts, start=1):
        expected = ranges.get(index)
        if expected is None:
            warnings.append(f"Paragraph {index} has {count} words (no expected range).")
            continue
        low, high = expected
        if count < low or count > high:
            errors.append(
                f"Paragraph {index} has {count} words; expected {low}–{high}."
            )

    page_count = pdf_page_count(pdf_path) if pdf_path and pdf_path.is_file() else None
    if page_count is not None and page_count != 1:
        errors.append(f"PDF has {page_count} page(s); it must be exactly one page.")

    bullets = skill_bullet_texts(paragraphs)
    if bullets and len(bullets) != 4:
        errors.append(f"Expected 3 skill bullets and 1 strongest-skill bullet, got {len(bullets)}.")
    low, high = BULLET_SENTENCE_RANGE
    for index, bullet in enumerate(bullets, start=1):
        count = sentence_count(bullet)
        if count < low or count > high:
            label = "Strongest skill" if index == 4 else f"Skill {index}"
            errors.append(
                f"{label} has {count} sentences; expected {low}–{high}."
            )

    return CheckResult(
        ok=not errors,
        errors=errors,
        warnings=warnings,
        paragraphs=paragraphs,
        word_counts=counts,
        page_count=page_count,
    )


# Bullet glyph is 13pt. ReportLab pushes the first line right when the glyph plus its
# 0.6em gap overruns leftIndent (1 + 4.55 + 7.8 = 13.35). 14pt keeps that offset at 0,
# so wrapped lines start at the same x as the first line of text, not under the bullet.
_BULLET_FONT_SIZE = 13
_BULLET_INDENT = 1
_TEXT_INDENT = 14


def build_cover_letter_pdf(
    text: str,
    output_path: Path,
    candidate_name: str = "",
    extra_header: str = "",
) -> Path:
    """Write a one-page PDF. Helvetica, 10pt, 16mm margins. Fails if it overflows one page."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError as exc:
        raise RuntimeError(
            "PDF generation needs reportlab. Install it with: pip install reportlab"
        ) from exc

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "LetterBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=13,
        spaceAfter=6,
    )
    lead = ParagraphStyle(
        "LetterLead",
        parent=body,
        spaceAfter=2,
    )
    bullet = ParagraphStyle(
        "LetterBullet",
        parent=body,
        leftIndent=_TEXT_INDENT,
        bulletIndent=_BULLET_INDENT,
        bulletFontName="Helvetica",
        bulletFontSize=_BULLET_FONT_SIZE,
        spaceAfter=3,
    )

    story = []
    if extra_header:
        story.append(Paragraph(_escape(extra_header).replace("\n", "<br/>"), lead))
        story.append(Spacer(1, 4 * mm))

    blocks = [block.strip() for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if block.strip()]
    for block in blocks:
        lines = block.splitlines()
        bullet_lines = [line for line in lines if line.strip().startswith("- ")]
        if bullet_lines:
            seen = 0
            for line in lines:
                stripped = line.strip()
                if not stripped:
                    continue
                if stripped.startswith("- "):
                    seen += 1
                    style = ParagraphStyle(
                        f"LetterBulletItem{id(story)}{seen}",
                        parent=bullet,
                        spaceAfter=6 if seen == len(bullet_lines) else 3,
                    )
                    story.append(Paragraph(_escape(stripped[2:].strip()), style, bulletText="\u2022"))
                else:
                    story.append(Paragraph(_escape(stripped), lead))
        else:
            story.append(Paragraph("<br/>".join(_escape(line) for line in lines), body))

    if candidate_name and not any(candidate_name in block for block in blocks[-2:]):
        story.append(Paragraph(_escape(candidate_name), body))

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Cover Letter",
        author=candidate_name,
    )
    doc.build(story)
    pages = pdf_page_count(output_path)
    if pages != 1:
        raise DocumentError(f"Cover letter PDF has {pages} pages; it must be exactly one page.")
    return output_path


def write_application_email(text: str, output_path: Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = text.strip() + "\n"
    output_path.write_text(payload, encoding="utf-8")
    return output_path


def default_output_paths(folder: Path, company: str) -> dict[str, Path]:
    def one(kind: str, suffix: str) -> Path:
        return adopt_filename(folder, document_filename(kind, company, suffix))

    return {
        "pdf": one("cover letter", "pdf"),
        "cv_pdf": one("cv", "pdf"),
        "cv_docx": one("cv", "docx"),
        "email": one("application email", "md"),
        "letter_text": one("cover letter", "txt"),
        "check": one("cover letter", "check.json"),
        "cv_check": one("cv", "check.json"),
    }


def skill_bullet_texts(paragraphs: list[str]) -> list[str]:
    """Return the text after the first colon in each '- ' bullet, document order."""
    found: list[str] = []
    for block in paragraphs:
        for line in block.splitlines():
            line = line.strip()
            if line.startswith("- ") or line.startswith("• "):
                body = line[2:].strip()
                _, _, rest = body.partition(":")
                found.append((rest or body).strip())
    return found


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
