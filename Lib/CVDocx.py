"""Engine 1: In-place OOXML (.docx) CV tailoring and LibreOffice PDF conversion."""

from __future__ import annotations

import copy
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


def _norm(text: str) -> str:
    return " ".join((text or "").split()).strip().lower()


def _iter_table_paragraphs(table: Any) -> list[Any]:
    out: list[Any] = []
    for row in table.rows:
        for cell in row.cells:
            out.extend(cell.paragraphs)
            for nested in cell.tables:
                out.extend(_iter_table_paragraphs(nested))
    return out


def _all_paragraphs(doc: Any) -> list[Any]:
    """Return all paragraphs in document body and tables in document order."""
    paras: list[Any] = list(doc.paragraphs)
    for table in doc.tables:
        paras.extend(_iter_table_paragraphs(table))
    return paras


def _clone_rpr(paragraph: Any) -> Any | None:
    for run in paragraph.runs:
        rpr = getattr(run._element, "rPr", None)
        if rpr is not None:
            return copy.deepcopy(rpr)
    return None


def _clear_runs(paragraph: Any) -> None:
    p_elem = paragraph._element
    from docx.oxml.ns import qn

    for child in list(p_elem):
        if child.tag in {qn("w:r"), qn("w:hyperlink")}:
            p_elem.remove(child)


def _append_run(paragraph: Any, text: str, rpr_template: Any | None, *, bold: bool | None = None) -> None:
    run = paragraph.add_run(text)
    if rpr_template is not None:
        cloned = copy.deepcopy(rpr_template)
        existing = getattr(run._element, "rPr", None)
        if existing is not None:
            run._element.replace(existing, cloned)
        else:
            run._element.insert(0, cloned)
    if bold is not None:
        run.bold = bold


def _replace_paragraph_text(paragraph: Any, new_text: str) -> None:
    rpr = _clone_rpr(paragraph)
    _clear_runs(paragraph)
    _append_run(paragraph, new_text, rpr)


def _reorder_paragraphs_in_parent(paragraphs: list[Any]) -> None:
    """Reorder existing <w:p> elements in-place inside their shared parent to match `paragraphs`."""
    if len(paragraphs) < 2:
        return
    elems = [p._element for p in paragraphs]
    parents = {el.getparent() for el in elems}
    if len(parents) != 1:
        return
    parent = next(iter(parents))
    if parent is None:
        return
    # Anchor at the earliest current sibling index among the matched elements.
    all_children = list(parent)
    indices = [all_children.index(el) for el in elems]
    first_idx = min(indices)
    anchor_prev = all_children[first_idx - 1] if first_idx > 0 else None
    for el in elems:
        parent.remove(el)
    if anchor_prev is None:
        for offset, el in enumerate(elems):
            parent.insert(offset, el)
    else:
        cur = anchor_prev
        for el in elems:
            cur.addnext(el)
            cur = el


def _find_summary_paragraph(paras: list[Any], master_summary: str) -> Any | None:
    target = _norm(master_summary)
    if target:
        for p in paras:
            if _norm(p.text) == target:
                return p
    # Fallback: first non-empty paragraph after a "Summary" heading.
    for idx, p in enumerate(paras):
        if _norm(p.text) in {"summary", "professional summary", "profile"}:
            for nxt in paras[idx + 1 :]:
                if _norm(nxt.text):
                    return nxt
    return None


def _match_skill_paragraph(paras: list[Any], label: str) -> Any | None:
    prefix = _norm(label) + ":"
    for p in paras:
        txt = _norm(p.text)
        if txt.startswith(prefix):
            return p
    # Fallback: label appears before first colon
    for p in paras:
        txt = _norm(p.text)
        head, sep, _ = txt.partition(":")
        if sep and _norm(label) == head:
            return p
    return None


def _rewrite_skill_paragraph(paragraph: Any, label: str, items: list[dict[str, Any]]) -> None:
    had_period = paragraph.text.rstrip().endswith(".")
    rpr = _clone_rpr(paragraph)
    _clear_runs(paragraph)
    _append_run(paragraph, f"{label}: ", rpr, bold=False)
    for idx, item in enumerate(items):
        if idx > 0:
            _append_run(paragraph, ", ", rpr, bold=False)
        _append_run(paragraph, str(item["text"]), rpr, bold=bool(item.get("bold")))
    if had_period:
        _append_run(paragraph, ".", rpr, bold=False)


def tailor_docx(
    source_docx: Path | str,
    tailored_cv: dict[str, Any],
    master_cv: dict[str, Any],
    output_docx: Path | str,
) -> Path:
    """Clone `source_docx` and apply Summary, Skill order/bolding, and bullet reordering in-place."""
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("DOCX tailoring requires python-docx. Install it with: pip install python-docx") from exc

    src = Path(source_docx)
    if not src.is_file():
        raise FileNotFoundError(f"Source DOCX not found: {src}")
    out = Path(output_docx)
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = Document(str(src))
    paras = _all_paragraphs(doc)

    # 1. Summary
    summary_para = _find_summary_paragraph(paras, str(master_cv.get("summary") or ""))
    if summary_para is not None and tailored_cv.get("summary"):
        _replace_paragraph_text(summary_para, str(tailored_cv["summary"]))

    # 2. Skills: reorder <w:p> nodes and update item bolding/order
    master_skill_paras: dict[str, Any] = {}
    for grp in master_cv.get("skills") or []:
        gid = str(grp.get("id") or "")
        label = str(grp.get("label") or "")
        matched = _match_skill_paragraph(paras, label)
        if matched is not None and gid:
            master_skill_paras[gid] = matched

    ordered_skill_paras: list[Any] = []
    for grp in tailored_cv.get("skills") or []:
        gid = str(grp.get("id") or "")
        p = master_skill_paras.get(gid)
        if p is not None:
            _rewrite_skill_paragraph(p, str(grp["label"]), list(grp.get("items") or []))
            ordered_skill_paras.append(p)
    if len(ordered_skill_paras) == len(master_skill_paras) and len(ordered_skill_paras) > 1:
        _reorder_paragraphs_in_parent(ordered_skill_paras)

    # 3. Experience bullets: reorder <w:p> nodes in-place without touching text or styles
    master_entries: dict[str, list[str]] = {}
    for sec in master_cv.get("sections") or []:
        for entry in sec.get("entries") or []:
            eid = str(entry.get("id") or "")
            if eid:
                master_entries[eid] = list(entry.get("bullets") or [])

    # Build lookup of normalized paragraph text -> list of paragraph objects (preserving doc order)
    para_by_text: dict[str, list[Any]] = {}
    for p in paras:
        key = _norm(p.text)
        if key:
            para_by_text.setdefault(key, []).append(p)

    for sec in tailored_cv.get("sections") or []:
        for entry in sec.get("entries") or []:
            eid = str(entry.get("id") or "")
            orig_bullets = master_entries.get(eid) or []
            new_bullets = list(entry.get("bullets") or [])
            if not orig_bullets or new_bullets == orig_bullets:
                continue
            # Match each tailored bullet text to its original paragraph
            matched_for_entry: list[Any] = []
            used_ids: set[int] = set()
            for b in new_bullets:
                candidates = para_by_text.get(_norm(b), [])
                chosen = next((c for c in candidates if id(c) not in used_ids), None)
                if chosen is None:
                    matched_for_entry = []
                    break
                used_ids.add(id(chosen))
                matched_for_entry.append(chosen)
            if len(matched_for_entry) == len(new_bullets) and len(matched_for_entry) > 1:
                _reorder_paragraphs_in_parent(matched_for_entry)

    doc.save(str(out))
    return out


def find_soffice() -> Path | None:
    """Locate LibreOffice soffice binary cross-platform (Linux, macOS, Windows)."""
    for cmd in ("soffice", "libreoffice"):
        found = shutil.which(cmd)
        if found:
            return Path(found)
    candidates = (
        Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
        Path("C:/Program Files/LibreOffice/program/soffice.exe"),
        Path("C:/Program Files (x86)/LibreOffice/program/soffice.exe"),
    )
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def convert_docx_to_pdf(docx_path: Path | str, pdf_path: Path | str) -> Path:
    """Convert a .docx file to PDF using LibreOffice headless with an isolated user profile."""
    soffice = find_soffice()
    if soffice is None:
        raise RuntimeError("LibreOffice (soffice) not found; cannot convert DOCX to PDF")
    src = Path(docx_path).resolve()
    dst = Path(pdf_path).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lo_profile_") as tmp:
        tmp_path = Path(tmp)
        user_dir = tmp_path / "profile"
        out_dir = tmp_path / "out"
        user_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            str(soffice),
            "--headless",
            "--nologo",
            "--nofirststartwizard",
            f"-env:UserInstallation={user_dir.as_uri()}",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(src),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        produced = out_dir / (src.stem + ".pdf")
        if proc.returncode != 0 or not produced.is_file():
            raise RuntimeError(
                f"LibreOffice DOCX->PDF conversion failed (exit {proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}"
            )
        shutil.move(str(produced), str(dst))
    return dst
