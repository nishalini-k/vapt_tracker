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


# ---------------------------------------------------------------- newer "Export ID" layout
V2_SAMPLE = """CONFIDENTIAL
T E C H N I C A L R E P O R T · G R E Y - B O X W E B A P P L I C A T I O N P E N E T R A T I O N T E S T I N G
Demo App
Prepared for Example Limited
REPORT ID
SB/Example/WAPT/2026/1
ASSESSMENT WINDOW
01 September 2026 – 20 October 2026
ISSUED
30 September 2026
All findings (2)
3.1 High findings (1)
#900001 HIGH VULNERABLE
Broken Access Control
CWE-284 · Improper Access Control A01 A01:2021 Broken Access Control
SUMMARY
Check permissions.
DESCRIPTION
Users can reach pages they should not.
AFFECTED INSTANCES (2)
https://demo.example.com/api/roles Vulnerable
https://demo.example.com/api/users/abc
(id) Confirmed
Fix
RECOMMENDATION
Enforce checks.
CVSS V3.1 SCORE
8.3
CVSS V3.1 METRICS
Attack vector Network
IMPACT
Access Compromised
CAUSE
Patch Management
REMEDIATION OWNER
System Administrator
CVSS V3.1 VECTOR
EFFORT
Easy
CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:L
GREY-BOX WEB APPLICATION PENETRATION TESTING — EXAMPLE LIMITED Confidential · Page 5 of 9
SB-AAAA-BBBB
Export ID SB-AAAA-BBBB
3.2 Medium findings (1)
#900002 MEDIUM CONFIRMED FIX
Rate Limiting Missing
CWE-770 · Allocation of Resources Without Limits or Throttling
DESCRIPTION
No throttling.
AFFECTED INSTANCES (1)
https://demo.example.comapi/auth/login (username)
RECOMMENDATION
Add limits.
CVSS V3.1 SCORE
4.8
IMPACT
User Account Compromise
CAUSE
Brute force Susceptibility
REMEDIATION OWNER
Developer
EFFORT
Medium
CVSS V3.1 VECTOR
CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:L
4. All in-scope assets (1)
ASSESSOR
Example InfoSec Private
Limited
contact@example.com
"""


def test_new_layout_is_detected_and_read():
	r = rp.parse_security_brigade(V2_SAMPLE)
	assert r["ok"] and r["warnings"] == []
	h = r["header"]
	assert (h["application"], h["report_date"], h["vendor"]) == ("Demo App", "2026-09-30", "Example InfoSec Private Limited")
	assert (r["assessment"]["start_date"], r["assessment"]["completion_date"]) == ("2026-09-01", "2026-10-20")
	a, b = r["findings"]
	assert (a["vendor_id"], a["severity"], a["vendor_status"], a["cvss_score"]) == ("#900001", "High", "Vulnerable", 8.3)
	assert (a["cause"], a["impact"], a["responsibility"], a["difficulty"]) == (
		"Insufficient Patch Management", "Access Compromised", "System Administrator", "Easy")
	assert a["cvss_vector"].startswith("CVSS:3.1/AV:N")
	assert [(i["url"], i["parameter"], i["status"]) for i in a["instances"]] == [
		("https://demo.example.com/api/roles", "", "Vulnerable"),
		("https://demo.example.com/api/users/abc", "id", "Confirmed Fixed")]
	assert (b["vendor_status"], b["cause"]) == ("Confirmed Fixed", "Brute Force Susceptibility")
	assert b["instances"][0]["url"] == "https://demo.example.com/api/auth/login"  # missing slash restored
	assert ("CWE", "CWE-284") in [(x["type"], x["id"]) for x in a["references"]]
	assert ("OWASP", "A01:2021") in [(x["type"], x["id"]) for x in a["references"]]


def test_new_layout_warns_when_a_value_is_unknown():
	r = rp.parse_security_brigade(V2_SAMPLE.replace("System Administrator", "Wizard"))
	assert any("Remediation Owner" in w for w in r["warnings"])
	assert r["findings"][0]["responsibility"] == "Other"
