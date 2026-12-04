"""Runs after install and after every migrate. Everything here is safe to run
again: it only creates what is missing and never overwrites what you changed."""

import frappe

from vapt_tracker.utils import COORDINATOR_ROLE, ENGINEER_ROLE, MANAGER_ROLE

ROLES = (COORDINATOR_ROLE, ENGINEER_ROLE, MANAGER_ROLE)
CLOUD_TEAM = "Cloud Team"


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	ensure_roles()
	ensure_cloud_team()
	ensure_settings()
	ensure_workspace()
	frappe.db.commit()


def ensure_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)


def ensure_cloud_team():
	if not frappe.db.exists("Responsible Team", CLOUD_TEAM):
		frappe.get_doc({"doctype": "Responsible Team", "team_name": CLOUD_TEAM}).insert(
			ignore_permissions=True
		)


def ensure_settings():
	doc = frappe.get_doc("VAPT Settings")
	changed = False
	if not doc.cloud_team:
		doc.cloud_team = CLOUD_TEAM
		changed = True
	if changed:
		doc.save(ignore_permissions=True)


def ensure_workspace():
	"""A desk workspace with shortcuts. A failure here must never block an install."""
	if frappe.db.exists("Workspace", "VAPT Tracker"):
		return
	try:
		shortcuts = [
			("Open the tracker", "URL", None, "/vapt"),
			("Findings", "DocType", "VAPT Finding", None),
			("Assessments", "DocType", "VAPT Assessment", None),
			("Applications", "DocType", "VAPT Application", None),
			("Teams", "DocType", "Responsible Team", None),
			("Settings", "DocType", "VAPT Settings", None),
		]
		content = [
			{"id": "vh", "type": "header", "data": {"text": '<span class="h4"><b>VAPT Tracker</b></span>', "col": 12}}
		]
		for i, (label, *_rest) in enumerate(shortcuts):
			content.append({"id": f"vs{i}", "type": "shortcut", "data": {"shortcut_name": label, "col": 3}})
		doc = frappe.get_doc(
			{
				"doctype": "Workspace",
				"name": "VAPT Tracker",
				"title": "VAPT Tracker",
				"label": "VAPT Tracker",
				"module": "VAPT Tracker",
				"public": 1,
				"content": frappe.as_json(content),
				"shortcuts": [
					{"label": label, "type": kind, "link_to": link, "url": url, "doc_view": "List" if kind == "DocType" else None}
					for (label, kind, link, url) in shortcuts
				],
			}
		)
		doc.insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(title="VAPT Tracker: could not create the desk workspace")
