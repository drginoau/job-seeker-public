from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from Tests.Support import copy_tracker

from Lib.Status import Status
from Lib.Tracker import (
    HEADERS_EN,
    HEADERS_ZH,
    add_row,
    ensure_schema,
    init_tracker,
    load_rows,
    load_skipped_jobs,
    set_status,
    skip_job,
)


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = copy_tracker(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_schema_has_no_status_column_and_35_headers(self):
        wb = load_workbook(self.path)
        ws = wb.active
        headers = [ws.cell(2, col).value for col in range(1, len(HEADERS_EN) + 1)]
        self.assertEqual(headers, HEADERS_EN)
        self.assertEqual(ws.freeze_panes, "F3")
        self.assertNotIn("Status", headers)
        self.assertNotIn("Contact 3", headers)
        self.assertEqual(headers[-1], "Notes")
        self.assertEqual(len(headers), 35)
        self.assertFalse(ws.cell(3, 1).value)
        self.assertEqual(load_rows(self.path), [])
        wb.close()

    def test_init_tracker_zh_headers_and_roundtrip(self):
        zh_path = Path(self.tmp.name) / "TrackerZH.xlsx"
        init_tracker(zh_path, language="zh")
        wb = load_workbook(zh_path)
        ws = wb.active
        headers = [ws.cell(2, col).value for col in range(1, len(HEADERS_ZH) + 1)]
        self.assertEqual(headers, HEADERS_ZH)
        self.assertEqual(ws.auto_filter.ref, "A2:AI3")
        wb.close()

        jno = add_row(
            zh_path,
            {
                "Company": "Dimpat Constructions",
                "Job Title": "Estimator",
                "Job URL": "https://www.seek.com.au/job/96355718",
                "Platform": "SEEK",
                "Application Method": "Platform",
                "Existing Materials": "CV",
                "Required Materials": "CV, Cover Letter",
                "Company Size": "10~50",
                "Notes": "SEEK Apply",
            },
        )
        self.assertEqual(jno, "001")
        rows = load_rows(zh_path)
        self.assertEqual(rows[0]["Application Method"], "Platform")
        self.assertEqual(rows[0]["Job URL"], "https://www.seek.com.au/job/96355718")
        self.assertEqual(rows[0]["Applied"], "No")
        self.assertEqual(rows[0]["Company Size"], "10~50")

    def test_add_row_assigns_next_job_no_hyperlink_and_colours(self):
        job_no = add_row(
            self.path,
            {
                "Company": "Northbrook Finance",
                "Job Title": "Graduate Accountant",
                "Job URL": "https://www.seek.com.au/job/12345",
                "Platform": "SEEK",
                "Website": "https://www.example.com",
                "LinkedIn": "https://www.linkedin.com/company/example",
                "Company Size": "80",
            },
        )
        self.assertEqual(job_no, "001")
        rows = load_rows(self.path)
        added = next(row for row in rows if row["Job No."] == "001")
        self.assertEqual(added["Status"], Status.FOUND.value)
        self.assertEqual(added["Applied"], "No")
        self.assertEqual(added["Contacted"], "No")
        self.assertEqual(added["Replied"], "No")
        self.assertEqual(added["Company"], "Northbrook Finance")
        self.assertEqual(added["Job URL"], "https://www.seek.com.au/job/12345")

        wb = load_workbook(self.path)
        ws = wb.active
        self.assertEqual(str(ws.cell(2, 2).fill.fgColor.rgb), "FF1F4E78")
        self.assertEqual(ws.cell(3, 1).number_format, "@")
        applied_cell = ws.cell(3, 2)
        self.assertEqual(applied_cell.value, "No")
        self.assertTrue(str(applied_cell.fill.fgColor.rgb).endswith("FCE4D6"))
        title_cell = ws.cell(3, HEADERS_EN.index("Job Title") + 1)
        self.assertEqual(title_cell.hyperlink.target, "https://www.seek.com.au/job/12345")
        website = ws.cell(3, HEADERS_EN.index("Website") + 1)
        self.assertEqual(website.value, "Website")
        self.assertIn("example.com", str(website.hyperlink.target))
        self.assertEqual(ws.cell(3, HEADERS_EN.index("Company Size") + 1).value, "50~200")
        self.assertIn("Last updated:", str(ws.cell(1, 1).value))
        self.assertEqual(ws.auto_filter.ref, "A2:AI3")
        wb.close()

    def test_set_status_applied_sets_yes_and_date(self):
        job_no = add_row(self.path, {"Company": "Riverbank Projects", "Job Title": "Junior Engineer"})
        set_status(self.path, job_no, {"Status": "Applied"})
        rows = {row["Job No."]: row for row in load_rows(self.path)}
        self.assertEqual(rows[job_no]["Status"], "Applied")
        self.assertEqual(rows[job_no]["Applied"], "Yes")
        self.assertTrue(str(rows[job_no]["Applied Date"]))
        wb = load_workbook(self.path)
        ws = wb.active
        applied = ws.cell(3, 2)
        self.assertEqual(applied.value, "Yes")
        self.assertTrue(str(applied.fill.fgColor.rgb).endswith("E2EFDA"))
        wb.close()

    def test_company_size_accepts_bands_and_rejects_invalid_text(self):
        jno = add_row(self.path, {"Company": "X", "Job Title": "Y", "Company Size": "1000+"})
        self.assertEqual(load_rows(self.path)[0]["Company Size"], "1000+")
        with self.assertRaises(ValueError):
            add_row(self.path, {"Company": "X", "Job Title": "Y", "Company Size": "large"})

    def test_rejected_is_pink(self):
        job_no = add_row(self.path, {"Company": "No Thanks Co", "Job Title": "Role"})
        set_status(self.path, job_no, {"Status": "Rejected"})
        wb = load_workbook(self.path)
        ws = wb.active
        applied = ws.cell(3, 2)
        self.assertEqual(applied.value, "No")
        self.assertTrue(str(applied.fill.fgColor.rgb).endswith("FCE4D6"))
        wb.close()

    def test_skip_job_releases_number_and_records_skipped(self):
        j1 = add_row(self.path, {"Company": "Mochen", "Job Title": "Estimator", "Job URL": "https://www.seek.com.au/job/999"})
        self.assertEqual(j1, "001")
        res = skip_job(self.path, "001", reason="Needs tender submission")
        self.assertEqual(res["skipped_job_no"], "001")
        self.assertEqual(load_rows(self.path), [])
        j2 = add_row(self.path, {"Company": "Dimpat", "Job Title": "Estimator"})
        self.assertEqual(j2, "001")
        skipped = load_skipped_jobs(self.path)
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["company"], "Mochen")

    def test_migrates_legacy_status_column_into_job_state(self):
        legacy_path = Path(self.tmp.name) / "Legacy.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.title = "Applications"
        legacy_headers = ["Job No.", "Status", *HEADERS_EN[1:]]
        for i, h in enumerate(legacy_headers, start=1):
            ws.cell(2, i, h)
        ws.cell(3, 1, "001")
        ws.cell(3, 2, "Drafting")
        ws.cell(3, 3, "No")
        ws.cell(3, 6, "Aspect Personnel")
        ws.cell(3, 7, "Junior Estimator")
        wb.save(legacy_path)
        wb.close()

        changed = ensure_schema(legacy_path)
        self.assertTrue(changed)
        rows = load_rows(legacy_path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Status"], "Drafting")
        wb2 = load_workbook(legacy_path)
        self.assertEqual(wb2.active.max_column, 35)
        self.assertEqual(wb2.active.cell(2, 2).value, "Applied")
        wb2.close()

    def test_application_method_only_three_values(self):
        from Lib.Tracker import parse_application_method

        self.assertEqual(parse_application_method("platform"), "Platform")
        self.assertEqual(parse_application_method("直接申请"), "Platform")
        self.assertEqual(parse_application_method("official website"), "Official Website")
        self.assertEqual(parse_application_method("Email"), "Email")
        with self.assertRaises(ValueError):
            parse_application_method("Direct application")

    def test_company_is_stored_without_legal_suffix(self):
        job_no = add_row(
            self.path,
            {"Company": "Harbour Ledger Pty Ltd", "Job Title": "Engineer"},
        )
        rows = {row["Job No."]: row for row in load_rows(self.path)}
        self.assertEqual(rows[job_no]["Company"], "Harbour Ledger")

    def test_skip_job_shifts_hyperlinks_cleanly_without_orphan_rows(self):
        from openpyxl import load_workbook
        from Lib.Tracker import skip_job

        add_row(
            self.path,
            {
                "Company": "First Co",
                "Job Title": "Role One",
                "Job URL": "https://au.seek.com/job/11111111",
            },
        )
        add_row(
            self.path,
            {
                "Company": "Second Co",
                "Job Title": "Role Two",
                "Job URL": "https://au.seek.com/job/22222222",
                "Website": "https://second.example.com",
                "LinkedIn": "https://www.linkedin.com/company/second-co",
            },
        )
        skip_job(self.path, "001", reason="not needed")

        wb = load_workbook(self.path)
        ws = wb.active
        self.assertEqual(ws.max_row, 3)
        self.assertEqual(ws["F3"].value, "Role Two")
        self.assertIsNotNone(ws["F3"].hyperlink)
        self.assertEqual(ws["F3"].hyperlink.target, "https://au.seek.com/job/22222222")
        self.assertEqual(ws["L3"].hyperlink.target, "https://second.example.com")
        self.assertEqual(ws["M3"].hyperlink.target, "https://www.linkedin.com/company/second-co")
        self.assertIsNone(ws["F4"].value)
        self.assertIsNone(ws["F4"].hyperlink)
        wb.close()

    def test_schema_migration_shifts_hyperlinks_and_repairs_orphan_url_row(self):
        from openpyxl import load_workbook

        # 1. Simulate Desktop corruption: F3 lacks hyperlink, F4 has stranded bare URL
        add_row(
            self.path,
            {
                "Company": "Todd Devine Homes",
                "Job Title": "Construction Estimator",
            },
        )
        wb = load_workbook(self.path)
        ws = wb.active
        ws["F4"] = "https://au.seek.com/job/96211279"
        ws["F4"].hyperlink = "https://au.seek.com/job/96211279"
        wb.save(self.path)
        wb.close()

        self.assertTrue(ensure_schema(self.path))
        wb2 = load_workbook(self.path)
        ws2 = wb2.active
        self.assertEqual(ws2.max_row, 3)
        self.assertEqual(ws2["F3"].value, "Construction Estimator")
        self.assertIsNotNone(ws2["F3"].hyperlink)
        self.assertEqual(ws2["F3"].hyperlink.target, "https://au.seek.com/job/96211279")
        wb2.close()

        # 2. Legacy 36-col -> 35-col migration preserves shifted Job Title / Website / LinkedIn hyperlinks
        legacy_path = self.path.parent / "LegacyLinks.xlsx"
        init_tracker(legacy_path, language="en")
        wb3 = load_workbook(legacy_path)
        ws3 = wb3.active
        ws3.insert_cols(2)
        ws3.cell(2, 2, "Status")
        ws3.cell(3, 1, "001")
        ws3.cell(3, 2, "Drafting")
        ws3.cell(3, 6, "Acme")
        ws3.cell(3, 7, "Estimator")
        ws3.cell(3, 7).hyperlink = "https://au.seek.com/job/33333333"
        ws3.cell(3, 13, "Website")
        ws3.cell(3, 13).hyperlink = "https://acme.example.com"
        wb3.save(legacy_path)
        wb3.close()

        self.assertTrue(ensure_schema(legacy_path))
        wb4 = load_workbook(legacy_path)
        ws4 = wb4.active
        self.assertEqual(ws4["F3"].value, "Estimator")
        self.assertEqual(ws4["F3"].hyperlink.target, "https://au.seek.com/job/33333333")
        self.assertEqual(ws4["L3"].hyperlink.target, "https://acme.example.com")
        wb4.close()


if __name__ == "__main__":
    unittest.main()
