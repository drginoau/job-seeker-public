"""Documents step: CV tailoring rules and the 011 Example City Council regression."""

from __future__ import annotations

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

from Tests.Support import FIXTURES, ROOT

from Lib.CV import (
    DEFAULT_SKILL_ORDER,
    load_cv,
    tailor_cv,
    validate_summary,
)
from Lib.Docs import DocumentError, build_cover_letter_pdf
from Lib.Letter import render_cover_letter, validate_documents_letter

FIXTURE = FIXTURES / "011"
BASE_CV = ROOT / "CV Template" / "CV.yaml"
CV_PDF = FIXTURE / "CV - Example City Council (Highlighted).pdf"
LETTER_PDF = FIXTURE / "Cover Letter - Example City Council.pdf"
LETTER_TXT = FIXTURE / "Cover Letter - Example City Council.txt"

SUMMARY = (
    "Graduate civil engineer with infrastructure planning and sample workflow automation. "
    "Supported sample local works through feasibility notes, tender packs and site inspections, "
    "matching the council's needs in civil infrastructure planning and delivery "
    "(Points 1-3 in Harbourline). "
    "Skilled in building sample workbooks that can help the council boost productivity while reducing operating costs "
    "(Point 1 in Northwind). "
    "Hold a current Working with Children Check and a full VIC driver licence."
)


def _choices(**overrides):
    data = {
        "summary": SUMMARY,
        "hard_rows": [],
        "role_rows": [],
        "bold_items": [],
        "matched_bullets": [],
    }
    data.update(overrides)
    return data


def _bullet_lists(data):
    found = []
    for section in data["sections"]:
        if not isinstance(section, dict) or "entries" not in section:
            continue
        for entry in section["entries"]:
            texts = []
            for bullet in entry.get("bullets") or []:
                texts.append(bullet["text"] if isinstance(bullet, dict) else bullet)
            found.append((section["title"], entry["org"], texts))
    return found


def _skill_lines(data):
    return [(line["label"], list(line["items"])) for line in data["skills"]["lines"]]


def _derive_choices(base, tailored, outline):
    """Recover the bot's choices from the approved CV yaml and the letter outline."""
    got = [line["label"] for line in tailored["skills"]["lines"]]
    pos = {name: index for index, name in enumerate(DEFAULT_SKILL_ORDER)}

    def in_default_order(labels):
        last = -1
        for label in labels:
            if label not in pos or pos[label] <= last:
                return False
            last = pos[label]
        return True

    split_at = len(got)
    for index in range(len(got) + 1):
        if in_default_order(got[index:]):
            split_at = index
            break
    moved = got[:split_at]
    hard = [label for label in moved if label == "Working Rights & Licences"]
    role = [label for label in moved if label not in hard]
    bold = []
    for line in tailored["skills"]["lines"]:
        for item in line["items"]:
            text = str(item).strip()
            if text.startswith("**") and text.endswith("**"):
                bold.append(text[2:-2])
    known = {text for _, _, texts in _bullet_lists(base) for text in texts}
    matched = []
    for section in tailored["sections"]:
        if not isinstance(section, dict):
            continue
        for entry in section.get("entries") or []:
            for bullet in entry.get("bullets") or []:
                if isinstance(bullet, dict) and bullet.get("highlight"):
                    matched.append(bullet["text"])
    missing = [text for text in matched if text not in known]
    if missing:
        raise AssertionError("highlighted bullet is not in the base CV")
    choices = dict(outline)
    choices.update(
        {
            "summary": " ".join(str(tailored["summary"]).split()),
            "hard_rows": hard,
            "role_rows": role,
            "bold_items": bold,
            "matched_bullets": matched,
        }
    )
    return choices


def _pdf_text(path):
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return len(reader.pages), "\n".join((page.extract_text() or "") for page in reader.pages)


def _text_positions(path):
    """Return (x, y, font_size, text) for each text draw on page 1."""
    from pypdf import PdfReader

    data = PdfReader(str(path)).pages[0].get_contents().get_data().decode("latin1")
    positions = []
    stack = []
    ctm = [1, 0, 0, 1, 0, 0]
    tm = [1, 0, 0, 1, 0, 0]
    tlm = tm[:]
    font_size = 10.0
    leading = 13.0
    tokens = re.findall(r"\((?:\\.|[^\\)])*\)|/[A-Za-z0-9]+|[-+]?\d*\.\d+|[-+]?\d+|[A-Za-z*]+", data)
    args: list[str] = []
    index = 0

    def take_cm(base, a, b, c, d, e, f):
        return [
            a * base[0] + c * base[1],
            b * base[0] + d * base[1],
            a * base[2] + c * base[3],
            b * base[2] + d * base[3],
            a * base[4] + c * base[5] + e,
            b * base[4] + d * base[5] + f,
        ]

    while index < len(tokens):
        token = tokens[index]
        if token == "q":
            stack.append(ctm[:])
            index += 1
            continue
        if token == "Q":
            ctm = stack.pop()
            index += 1
            continue
        if token == "cm":
            a, b, c, d, e, f = map(float, args[-6:])
            ctm = take_cm(ctm, a, b, c, d, e, f)
            args = []
            index += 1
            continue
        if token == "BT":
            tm = [1, 0, 0, 1, 0, 0]
            tlm = tm[:]
            args = []
            index += 1
            continue
        if token == "ET":
            args = []
            index += 1
            continue
        if token == "Tm":
            a, b, c, d, e, f = map(float, args[-6:])
            tm = [a, b, c, d, e, f]
            tlm = tm[:]
            args = []
            index += 1
            continue
        if token == "Td":
            tx, ty = map(float, args[-2:])
            tlm = [tlm[0], tlm[1], tlm[2], tlm[3], tlm[4] + tx, tlm[5] + ty]
            tm = tlm[:]
            args = []
            index += 1
            continue
        if token == "T*":
            tlm = [tlm[0], tlm[1], tlm[2], tlm[3], tlm[4], tlm[5] - leading]
            tm = tlm[:]
            args = []
            index += 1
            continue
        if token == "TL":
            leading = float(args[-1])
            args = []
            index += 1
            continue
        if token == "Tf":
            font_size = float(args[-1])
            args = []
            index += 1
            continue
        if token == "Tj":
            x = ctm[0] * tm[4] + ctm[2] * tm[5] + ctm[4]
            y = ctm[1] * tm[4] + ctm[3] * tm[5] + ctm[5]
            positions.append((x, y, font_size, args[-1]))
            args = []
            index += 1
            continue
        if token in {"Tw", "rg", "RG"}:
            args = []
            index += 1
            continue
        args.append(token)
        index += 1
    return positions


class SummaryTests(unittest.TestCase):
    def test_fixture_summary_is_accepted(self):
        self.assertEqual(validate_summary(SUMMARY), " ".join(SUMMARY.split()))

    def test_bad_summary_words(self):
        cases = {
            "recent": SUMMARY.replace("Supported", "Supported recent work and"),
            "years": SUMMARY.replace("Supported", "Supported two years of"),
            "2024": SUMMARY.replace("Supported", "In 2024, supported"),
            "University": SUMMARY.replace("Graduate civil", "University graduate civil"),
            "digits": SUMMARY.replace("Supported", "Supported 15"),
            "Victorian": SUMMARY.replace("full VIC", "full Victorian"),
            "Council": SUMMARY.replace("the council", "the Council"),
            "Northwind": SUMMARY.replace("Supported", "At Northwind, supported"),
        }
        for label, text in cases.items():
            with self.subTest(label=label):
                with self.assertRaises(DocumentError):
                    validate_summary(text)
        with self.assertRaises(DocumentError):
            validate_summary("One sentence only. Two sentences only.")
        extra = SUMMARY + " A fifth sentence is too many for this summary."
        with self.assertRaises(DocumentError):
            validate_summary(extra)


class CvRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = load_cv(BASE_CV)

    def test_working_rights_order_and_bold_front(self):
        plain = tailor_cv(self.base, _choices())
        items = dict(_skill_lines(plain))["Working Rights & Licences"]
        self.assertEqual(
            items,
            [
                "Full working rights",
                "Full VIC driver licence",
                "Working with Children Check (WWCC)",
            ],
        )
        bold = tailor_cv(
            self.base,
            _choices(bold_items=["Working with Children Check (WWCC)", "Full VIC driver licence"]),
        )
        self.assertEqual(
            dict(_skill_lines(bold))["Working Rights & Licences"],
            [
                "**Full VIC driver licence**",
                "**Working with Children Check (WWCC)**",
                "Full working rights",
            ],
        )
        for label, row_items in _skill_lines(bold):
            self.assertNotIn("**", label)

    def test_bold_on_forbidden_rows(self):
        with self.assertRaises(DocumentError) as data_analysis:
            tailor_cv(self.base, _choices(bold_items=["MATLAB"]))
        self.assertIn("Data Analysis", str(data_analysis.exception))
        with self.assertRaises(DocumentError) as drafting:
            tailor_cv(self.base, _choices(bold_items=["3ds Max"]))
        self.assertIn("Drafting", str(drafting.exception))
        with self.assertRaises(DocumentError) as label:
            tailor_cv(self.base, _choices(bold_items=["Data Analysis"]))
        self.assertIn("never bold", str(label.exception))
        autocad = tailor_cv(self.base, _choices(bold_items=["AutoCAD"]))
        drafting_items = dict(_skill_lines(autocad))["Drafting & Modelling"]
        self.assertEqual(
            drafting_items,
            ["**AutoCAD (AutoLISP)**", "3ds Max", "Shapr3D"],
        )
        from_jd = tailor_cv(self.base, _choices(jd="Drawings are prepared in AutoCAD."))
        self.assertEqual(dict(_skill_lines(from_jd))["Drafting & Modelling"][0], "**AutoCAD (AutoLISP)**")

    def test_bullet_reorder_keeps_relative_order(self):
        original = dict((org, texts) for _, org, texts in _bullet_lists(self.base))
        harbourline = original["Harbourline Consulting"]
        scrambled = [harbourline[4], harbourline[1], harbourline[3]]
        tailored = tailor_cv(self.base, _choices(matched_bullets=scrambled))
        updated = dict((org, texts) for _, org, texts in _bullet_lists(tailored))
        self.assertEqual(
            updated["Harbourline Consulting"],
            [harbourline[1], harbourline[3], harbourline[4], harbourline[0], harbourline[2]],
        )
        self.assertEqual(
            [org for _, org, _ in _bullet_lists(tailored)],
            [org for _, org, _ in _bullet_lists(self.base)],
        )
        for texts in updated.values():
            for text in texts:
                self.assertNotIn("**", text)
        with self.assertRaises(DocumentError):
            tailor_cv(self.base, _choices(matched_bullets=["This bullet is not on the CV."]))

    def test_internships_section_is_placed(self):
        moved = load_cv(BASE_CV)
        sections = moved["sections"]
        intern = next(section for section in sections if isinstance(section, dict) and section.get("title") == "Internships")
        intern["title"] = "Internship"
        sections.remove(intern)
        sections.append(intern)
        tailored = tailor_cv(moved, _choices())
        titles = [section.get("title") for section in tailored["sections"] if isinstance(section, dict)]
        self.assertLess(titles.index("Academic Experience"), titles.index("Internships"))
        self.assertLess(titles.index("Internships"), titles.index("Education"))

    def test_skill_rows_hard_then_role_then_default(self):
        tailored = tailor_cv(
            self.base,
            _choices(
                hard_rows=["Working Rights & Licences"],
                role_rows=["Data Analysis"],
            ),
        )
        labels = [label for label, _ in _skill_lines(tailored)]
        self.assertEqual(
            labels,
            [
                "Working Rights & Licences",
                "Data Analysis",
                "Structural Analysis & Design",
                "Drafting & Modelling",
                "Estimating",
            ],
        )
        self.assertTrue(tailored["skills_under_summary"])


class LetterRuleTests(unittest.TestCase):
    def test_overflow_fails(self):
        text = "\n\n".join(["This sentence is long enough to wrap the page. " * 40] * 40)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(DocumentError) as raised:
                build_cover_letter_pdf(text, Path(tmp) / "letter.pdf", candidate_name="Alex Example")
        self.assertIn("one page", str(raised.exception))

    def test_forbidden_phrases(self):
        outline = json.loads((FIXTURE / "Outline.json").read_text(encoding="utf-8"))
        text = render_cover_letter(outline, for_documents=True)
        validate_documents_letter(text, ["Northwind", "Northwind Construction"])
        with self.assertRaises(DocumentError) as china:
            validate_documents_letter(text.replace("At Harbourline", "At Harbourline in China"), ["Northwind"])
        self.assertIn("in China", str(china.exception))
        with self.assertRaises(DocumentError) as named:
            validate_documents_letter(text.replace("my last company", "Northwind"), ["Northwind"])
        self.assertIn("last company", str(named.exception))
        with self.assertRaises(DocumentError):
            validate_documents_letter(text.replace("(Paragraph 2)", "(section 2)"), ["Northwind"])


class ExampleCouncilRegressionTests(unittest.TestCase):
    def test_011_outputs_match_fixtures(self):
        base = load_cv(BASE_CV)
        tailored_fixture = load_cv(FIXTURE / "CV - Example City Council.yaml")
        outline = json.loads((FIXTURE / "Outline.json").read_text(encoding="utf-8"))
        choices = _derive_choices(base, tailored_fixture, outline)
        produced = tailor_cv(base, choices)
        self.assertEqual(_skill_lines(produced), _skill_lines(tailored_fixture))
        self.assertEqual(_bullet_lists(produced), _bullet_lists(tailored_fixture))
        self.assertEqual(" ".join(produced["summary"].split()), " ".join(tailored_fixture["summary"].split()))
        letter = render_cover_letter(choices, for_documents=True)
        self.assertEqual(letter, LETTER_TXT.read_text(encoding="utf-8"))

        script = ROOT / "Skills" / "3 Writer" / "Scripts" / "BuildDocuments.py"
        spec = importlib.util.spec_from_file_location("build_documents_cli", script)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            choices_path = folder / "choices.json"
            choices_path.write_text(json.dumps(choices, ensure_ascii=False), encoding="utf-8")
            code = module.main(
                ["--folder", str(folder), "--choices", str(choices_path), "--cv", str(BASE_CV)]
            )
            self.assertEqual(code, 0)
            cv_out = folder / "CV - Example City Council (Highlighted).pdf"
            letter_out = folder / "Cover Letter - Example City Council.pdf"
            self.assertTrue(cv_out.is_file())
            self.assertTrue(letter_out.is_file())
            cv_pages, cv_text = _pdf_text(cv_out)
            fix_cv_pages, fix_cv_text = _pdf_text(CV_PDF)
            self.assertEqual(cv_pages, 2)
            self.assertEqual(fix_cv_pages, 2)
            self.assertEqual(cv_text, fix_cv_text)
            letter_pages, letter_text = _pdf_text(letter_out)
            fix_letter_pages, fix_letter_text = _pdf_text(LETTER_PDF)
            self.assertEqual(letter_pages, 1)
            self.assertEqual(fix_letter_pages, 1)
            self.assertEqual(letter_text, fix_letter_text)
            self._assert_bullet_geometry(letter_out)

    def _assert_bullet_geometry(self, path):
        positions = _text_positions(path)
        body_sizes = {size for _, _, size, _ in positions if size < 12}
        self.assertEqual(body_sizes, {10.0})
        bullet_sizes = {size for _, _, size, _ in positions if size >= 12}
        self.assertTrue(bullet_sizes)
        self.assertTrue(all(size > 10 for size in bullet_sizes))
        lines: dict[float, list[tuple[float, float]]] = {}
        for x, y, size, _text in positions:
            lines.setdefault(round(y, 2), []).append((x, size))
        bullet_ys = sorted((y for y, parts in lines.items() if any(size >= 12 for _, size in parts)), reverse=True)
        self.assertGreaterEqual(len(bullet_ys), 4)
        body_x = min(x for x, size in (part for parts in lines.values() for part in parts) if size < 12)
        for bullet_y in bullet_ys:
            text_xs = []
            for y in sorted(lines, reverse=True):
                if y > bullet_y + 0.1 or y < bullet_y - 80:
                    continue
                xs = [x for x, size in lines[y] if size < 12]
                if not xs:
                    continue
                if min(xs) <= body_x + 1:
                    if y < bullet_y:
                        break
                    continue
                text_xs.extend(xs)
            self.assertGreaterEqual(len(text_xs), 2, bullet_y)
            self.assertTrue(all(abs(x - text_xs[0]) < 0.2 for x in text_xs), text_xs)


if __name__ == "__main__":
    unittest.main()
