"""Tests for the report reader, using a small made-up report in Security Brigade's layout.

Run from the repo root:  python3 -m unittest vapt_tracker.tests.test_report_parser
"""
import unittest

from vapt_tracker import report_parser as rp

SAMPLE = """Web Application Penetration Testing of
Demo Portal for Example Finance
Pvt Ltd
2
3
Contents
CREATED BY
Asha Rao
APPROVED BY
Vik Mehta
DATE
2026-03-02
EXAMPLE SECURITY LTD
1 Main Road,
Pune - 411001
P a g e | 2
Breakdown
High Risk
Insufficient Authorization
Timelines
The project Demo Portal was started on 2026-02-01 and completed on 2026-02-28.
Grey-Box Web Application Penetration Testing
P a g e | 6
Vulnerabilities
Title
Risk
Status
Weak Session-Handling On Login
Missing Security Headers
High
Low
Vulnerable
Vulnerable
P a g e | 8
High Risk Vulnerable
Weak Session
Handling On Login
Proof-Of-Concept
We logged in twice.
Integrity Compromise
Impact
Insufficient Authorization
Cause
Developer
Responsibility
Easy
Difficulty
Critical / CVSS Base Score: 7.5
CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N
Description
Sessions are not rotated
after login.
Recommendations
1. Rotate the session id.
Instances
https://demo.example.com
URL Parameters Status POC
/login sessionid Vulnerable
/account/profile/ctx Vulnerable
Common Weakness Enumeration (CWE)
CWE-384
Reference Documents
https://owasp.org/session
P a g e | 12
Missing Security Headers
Low Risk
Description
Headers are missing.
Information Disclosure
Impact
Insecure Configuration
Cause
Developer
Responsibility
Medium
Difficulty
Low / CVSS Base Score: 3.1
CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N
Recommendations
Add the headers.
Instances
URL Parameters Status POC
/ Vulnerable
Recommendation
"""


class ParserTests(unittest.TestCase):
	def setUp(self):
		self.r = rp.parse_security_brigade(SAMPLE)

	def test_cover_page(self):
		h = self.r["header"]
		self.assertEqual(h["application"], "Demo Portal")
		self.assertEqual(h["report_date"], "2026-03-02")
		self.assertEqual(h["vendor"], "Example Security Ltd")
		self.assertEqual(h["created_by"], "Asha Rao")
		a = self.r["assessment"]
		self.assertEqual((a["start_date"], a["completion_date"]), ("2026-02-01", "2026-02-28"))
		self.assertEqual(a["assessment_type"], "Grey-Box Web Application")

	def test_both_title_layouts_and_hyphen_from_summary_table(self):
		titles = [f["title"] for f in self.r["findings"]]
		self.assertEqual(titles, ["Weak Session-Handling On Login", "Missing Security Headers"])
		self.assertEqual([f["severity"] for f in self.r["findings"]], ["High", "Low"])
		self.assertEqual(self.r["warnings"], [])

	def test_fields(self):
		f = self.r["findings"][0]
		self.assertEqual(f["cvss_score"], 7.5)
		self.assertTrue(f["cvss_vector"].startswith("CVSS:3.1/"))
		self.assertEqual((f["cause"], f["impact"], f["responsibility"], f["difficulty"]),
		                 ("Insufficient Authorization", "Integrity Compromise", "Developer", "Easy"))
		self.assertEqual(f["description"], "Sessions are not rotated after login.")
		self.assertEqual(f["recommendation"], "1. Rotate the session id.")
		self.assertEqual([(i["url"], i["parameter"]) for i in f["instances"]],
		                 [("https://demo.example.com/login", "sessionid"), ("https://demo.example.com/account/profile/ctx", "")])
		self.assertEqual(f["references"][0]["id"], "CWE-384")

	def test_not_a_report(self):
		r = rp.parse_security_brigade("Hello\nthis is not a report")
		self.assertFalse(r["ok"])
		self.assertTrue(r["warnings"])

	def test_ids_are_ordinal(self):
		self.assertEqual([f["vendor_id"] for f in self.r["findings"]], ["SB-01", "SB-02"])


if __name__ == "__main__":
	unittest.main()
