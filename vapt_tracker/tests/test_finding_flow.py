"""Integration tests that need a Frappe site:

    bench --site vapt.local run-tests --app vapt_tracker

They create their own records and roll back afterwards.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

CLOUD = "Cloud Team"
APP_TEAM = "Test Payments Team"


def make_team(name):
	if not frappe.db.exists("Responsible Team", name):
		frappe.get_doc({"doctype": "Responsible Team", "team_name": name}).insert(ignore_permissions=True)
	return name


def make_app(name, cloud_owns=0):
	if frappe.db.exists("VAPT Application", name):
		return name
	return frappe.get_doc(
		{
			"doctype": "VAPT Application",
			"application_name": name,
			"application_team": APP_TEAM,
			"cloud_owns_application_findings": cloud_owns,
		}
	).insert(ignore_permissions=True).name


def make_assessment(app):
	frappe.flags.in_import = True
	try:
		return frappe.get_doc(
			{
				"doctype": "VAPT Assessment",
				"application": app,
				"planned_start_date": frappe.utils.nowdate(),
				"start_date": frappe.utils.nowdate(),
				"status": "Assessment In Progress",
				"assessment_type": "Other",
			}
		).insert(ignore_permissions=True).name
	finally:
		frappe.flags.in_import = False


def make_finding(assessment, ftype="Application", sev="High", **kw):
	return frappe.get_doc(
		{
			"doctype": "VAPT Finding",
			"assessment": assessment,
			"finding_type": ftype,
			"title": kw.pop("title", "Test finding"),
			"affected_item": "/x",
			"severity": sev,
			"date_identified": frappe.utils.nowdate(),
			**kw,
		}
	).insert(ignore_permissions=True)


class TestFindingFlow(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		make_team(CLOUD)
		make_team(APP_TEAM)
		self.plain = make_app("Test Plain App")
		self.cloudapp = make_app("Test Cloud App", cloud_owns=1)

	def test_ownership(self):
		a = make_assessment(self.plain)
		self.assertEqual(make_finding(a, "Application").responsible_team, APP_TEAM)
		self.assertEqual(make_finding(a, "Server").responsible_team, CLOUD)
		b = make_assessment(self.cloudapp)
		self.assertEqual(make_finding(b, "Application").responsible_team, CLOUD)

	def test_target_date_follows_severity(self):
		f = make_finding(make_assessment(self.plain), sev="Critical")
		self.assertEqual(frappe.utils.date_diff(f.target_date, f.date_identified), 15)

	def test_cannot_close_until_prod_is_fixed(self):
		f = make_finding(make_assessment(self.plain))
		self.assertRaises(frappe.ValidationError, f.change_status, "Closed")
		f.reload()
		f.set_environment("Prod", "Fixed")
		f.reload()
		f.change_status("Closed")
		f.reload()
		self.assertEqual(f.status, "Closed")
		self.assertTrue(f.closure_date)

	def test_reopen_resets_environments(self):
		f = make_finding(make_assessment(self.plain))
		f.set_environment("UAT", "Fixed")
		f.reload()
		f.set_environment("Prod", "Fixed")
		f.reload()
		f.change_status("Reopened")
		f.reload()
		self.assertEqual((f.uat_state, f.prod_state), ("Pending", "Pending"))
		self.assertFalse(f.closure_date)

	def test_owner_change_needs_a_reason(self):
		from vapt_tracker import api

		f = make_finding(make_assessment(self.plain))
		self.assertRaises(frappe.ValidationError, api.change_owner, f.name, CLOUD, "  ")
		api.change_owner(f.name, CLOUD, "Needs infrastructure change")
		f.reload()
		self.assertEqual(f.responsible_team, CLOUD)
		self.assertTrue(f.owner_overridden)
		self.assertTrue([r for r in f.status_log if r.event.startswith("Owner")])

	def test_every_change_is_logged(self):
		f = make_finding(make_assessment(self.plain))
		before = len(f.status_log)
		f.change_status("Addressed")
		f.reload()
		self.assertGreater(len(f.status_log), before)

	def test_bootstrap_shape(self):
		from vapt_tracker import api

		make_finding(make_assessment(self.plain))
		data = api.bootstrap()
		for key in ("asOf", "quarter", "user", "teams", "apps", "findings", "sla", "vocab"):
			self.assertIn(key, data)
		self.assertIn("Informational", data["vocab"]["severities"])
