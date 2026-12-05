"""Business-rule tests. They need no Frappe site:

    python -m unittest vapt_tracker.tests.test_rules   (from the app folder)
"""

import unittest
from datetime import date

from vapt_tracker import rules


class OwnershipRule(unittest.TestCase):
	cloud = "Cloud Team"

	def owner(self, ftype, cloud_owns, team="Payments Team"):
		return rules.determine_responsible_team(ftype, cloud_owns, team, self.cloud)

	def test_server_findings_always_go_to_cloud(self):
		self.assertEqual(self.owner("Server", False), self.cloud)
		self.assertEqual(self.owner("Server", True), self.cloud)

	def test_application_findings_follow_the_application_team(self):
		self.assertEqual(self.owner("Application", False), "Payments Team")

	def test_cloud_owned_application_keeps_everything(self):
		self.assertEqual(self.owner("Application", True), self.cloud)

	def test_unknown_type_is_rejected(self):
		with self.assertRaises(ValueError):
			self.owner("Network", False)


class CvssHelpers(unittest.TestCase):
	def test_bands(self):
		cases = {10: "Critical", 9.0: "Critical", 8.9: "High", 7.0: "High", 6.9: "Medium", 4.0: "Medium",
			3.9: "Low", 0.1: "Low", 0: "Informational"}
		for score, band in cases.items():
			self.assertEqual(rules.severity_from_cvss(score), band, score)
		self.assertIsNone(rules.severity_from_cvss(None))

	def test_vector_parsing(self):
		v = rules.parse_cvss_vector("CVSS:3.1/AV:A/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N")
		self.assertEqual(v["version"], "3.1")
		self.assertEqual((v["AV"], v["C"], v["A"]), ("A", "H", "N"))
		self.assertIsNone(rules.parse_cvss_vector("not a vector"))
		self.assertIsNone(rules.parse_cvss_vector(""))


class StatusAndFlags(unittest.TestCase):
	today = date(2026, 12, 4)

	def test_closing_needs_prod_fixed_or_na(self):
		self.assertTrue(rules.can_close("Fixed"))
		self.assertTrue(rules.can_close("N/A"))
		self.assertFalse(rules.can_close("Pending"))

	def test_coordinator_only_statuses(self):
		self.assertEqual(set(rules.COORDINATOR_ONLY_STATUSES), {"Reconfirmation", "Reopened", "Closed"})

	def test_overdue_and_days(self):
		f = rules.compute_flags("Open", "Low", date(2026, 12, 1), self.today)
		self.assertEqual((f["is_overdue"], f["days_remaining"]), (1, -3))
		f = rules.compute_flags("Open", "Low", date(2026, 12, 10), self.today)
		self.assertEqual((f["is_overdue"], f["days_remaining"]), (0, 6))

	def test_closed_is_never_overdue(self):
		f = rules.compute_flags("Closed", "High", date(2026, 1, 1), self.today)
		self.assertEqual((f["is_overdue"], f["days_remaining"], f["needs_escalation"]), (0, 0, 0))

	def test_escalation(self):
		# Critical, 7+ days late
		self.assertEqual(rules.compute_flags("Open", "Critical", date(2026, 11, 20), self.today)["needs_escalation"], 1)
		# High but only 3 days late
		self.assertEqual(rules.compute_flags("Open", "High", date(2026, 12, 1), self.today)["needs_escalation"], 0)
		# Medium never escalates for lateness
		self.assertEqual(rules.compute_flags("Open", "Medium", date(2026, 1, 1), self.today)["needs_escalation"], 0)
		# Reopened Critical escalates at once
		self.assertEqual(rules.compute_flags("Reopened", "Critical", date(2027, 1, 1), self.today)["needs_escalation"], 1)

	def test_completion(self):
		self.assertEqual(rules.completion_percent(0, 0), 0)
		self.assertEqual(rules.completion_percent(1, 4), 25)


class Quarters(unittest.TestCase):
	def test_april_financial_year(self):
		q = rules.quarter_info(date(2025, 12, 10), 4)
		self.assertEqual((q["quarter"], q["label"], q["financial_year"]), ("Q3", "Q3 FY25-26", "FY 2025-26"))
		self.assertEqual((q["start"], q["end"]), (date(2025, 10, 1), date(2025, 12, 31)))
		q = rules.quarter_info(date(2026, 1, 29), 4)
		self.assertEqual(q["label"], "Q4 FY25-26")
		self.assertEqual(rules.quarter_info(date(2026, 4, 1), 4)["label"], "Q1 FY26-27")

	def test_calendar_year(self):
		self.assertEqual(rules.quarter_info(date(2026, 2, 1), 1)["label"], "Q1 FY26")

	def test_ordering(self):
		a = rules.quarter_info(date(2025, 12, 10))["order"]
		b = rules.quarter_info(date(2026, 4, 2))["order"]
		self.assertLess(a, b)


class SeedFile(unittest.TestCase):
	def test_report_data_is_complete(self):
		import json, os
		path = os.path.join(os.path.dirname(rules.__file__), "seed_data", "security_brigade_transact_explorer.json")
		d = json.load(open(path, encoding="utf-8"))
		fs = d["findings"]
		self.assertEqual(len(fs), 16)
		counts = {}
		for f in fs:
			counts[f["severity"]] = counts.get(f["severity"], 0) + 1
			self.assertIn(f["severity"], rules.SEVERITIES)
			self.assertIn(f["impact"], rules.IMPACTS)
			self.assertIn(f["cause"], rules.CAUSES)
			self.assertIn(f["responsibility"], rules.RESPONSIBILITIES)
			self.assertIn(f["difficulty"], rules.DIFFICULTIES)
			self.assertTrue(rules.parse_cvss_vector(f["cvss_vector"]))
			self.assertTrue(f["description"] and f["recommendation"])
			self.assertTrue(f["instances"], f["title"])
		self.assertEqual(counts, {"High": 2, "Medium": 3, "Low": 9, "Informational": 2})
		self.assertEqual(len({f["vendor_id"] for f in fs}), 16)


if __name__ == "__main__":
	unittest.main()


class Justification(unittest.TestCase):
	def test_needs_a_listed_category(self):
		self.assertIsNotNone(rules.check_justification("", "A proper explanation here"))
		self.assertIsNotNone(rules.check_justification("Made up", "A proper explanation here"))

	def test_needs_a_real_explanation(self):
		cat = rules.JUSTIFICATION_CATEGORIES[0]
		self.assertIsNotNone(rules.check_justification(cat, "  too short "))
		self.assertIsNotNone(rules.check_justification(cat, None))

	def test_accepts_category_and_text(self):
		for cat in rules.JUSTIFICATION_CATEGORIES:
			self.assertIsNone(rules.check_justification(cat, "Vendor patch is not available until Q2."))
