"""One-time setup for the VAPT module, called from the patches in patches.txt.

Safe to run again: it only creates what is missing and never changes or
deletes anything that already exists.
"""

import frappe

from timestamp.timestamp.vapt.utils import TEAM_DOCTYPE, VAPT_ROLES, get_cloud_team


def ensure_roles():
	for role in VAPT_ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)


def ensure_cloud_team():
	"""The Cloud Team is a User Group; create an empty one if it is missing.

	User Group makes members mandatory, but the real members are only known
	later, so the group is created empty; add members from the User Group form.
	"""
	team = get_cloud_team()
	if not frappe.db.exists(TEAM_DOCTYPE, team):
		doc = frappe.get_doc({"doctype": TEAM_DOCTYPE, "__newname": team})
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True)


def setup():
	ensure_roles()
	ensure_cloud_team()
	frappe.db.commit()
