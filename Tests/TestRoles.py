from __future__ import annotations

import unittest

from Tests.Support import ROOT  # noqa: F401

from Lib.Roles import match_target_roles

ROLES = ["Senior Building Engineer", "Senior Bridge Engineer"]


class TargetRoleTests(unittest.TestCase):
    def test_unrelated_is_mismatch(self):
        status, reason = match_target_roles("Graduate Accountant", ROLES)
        self.assertEqual(status, "mismatch")
        self.assertIn("Graduate Accountant", reason)

        status, _ = match_target_roles("Research Associate", ROLES)
        self.assertEqual(status, "mismatch")

        status, _ = match_target_roles("Site-Based Technician", ROLES)
        self.assertEqual(status, "mismatch")

    def test_shared_discipline_or_seniority_gap_is_partial(self):
        status, reason = match_target_roles("Junior Engineer", ROLES)
        self.assertEqual(status, "partial")
        self.assertIn("partly related", reason)

        status, _ = match_target_roles("Senior Structural Engineer", ROLES)
        self.assertEqual(status, "partial")

        status, _ = match_target_roles("Building Engineer", ROLES)
        self.assertEqual(status, "partial")

    def test_same_role_is_a_match(self):
        status, reason = match_target_roles("Senior Building Engineer", ROLES)
        self.assertEqual(status, "match")
        self.assertEqual(reason, "")

        status, _ = match_target_roles("Senior Bridge Engineer", ROLES)
        self.assertEqual(status, "match")

    def test_empty_targets_do_not_filter(self):
        status, reason = match_target_roles("Graduate Accountant", [])
        self.assertEqual(status, "match")
        self.assertEqual(reason, "")


if __name__ == "__main__":
    unittest.main()
