"""Create the VAPT applications and their owning teams.

Run (safe to repeat; existing records are left as they are):

    bench --site site1.local execute timestamp.timestamp.vapt.load_applications.run

Teams are User Groups. Missing ones are created empty: add their members
afterwards from the User Group form (User Group list > open the team).
"""

import frappe

from timestamp.timestamp.vapt.utils import TEAM_DOCTYPE, get_cloud_team

# (application name, owning team, cloud team owns application findings too)
APPLICATIONS = [
	("Audit", "Audit Team", 0),
	("Audit - CT", "Audit Team", 0),
	("Customer Grievance Redressal Management System (CGRM)", "Grievance Team", 0),
	("Fast Collect", "Collections Team", 0),
	("Sparc", "Sparc Team", 0),
	("Transact Explorer", "Cloud Team", 1),
]


def ensure_team(team):
	if frappe.db.exists(TEAM_DOCTYPE, team):
		return False
	doc = frappe.get_doc({"doctype": TEAM_DOCTYPE, "__newname": team})
	doc.flags.ignore_mandatory = True  # members are added later from the form
	doc.insert(ignore_permissions=True)
	return True


def run():
	frappe.set_user("Administrator")
	get_cloud_team()  # fails early with a clear message if the setting is wrong
	teams_created, apps_created, apps_existing = [], [], []

	for name, team, cloud_owns in APPLICATIONS:
		if ensure_team(team):
			teams_created.append(team)
		if frappe.db.exists("VAPT Application", name):
			apps_existing.append(name)
			continue
		frappe.get_doc(
			{
				"doctype": "VAPT Application",
				"application_name": name,
				"application_team": team,
				"cloud_owns_application_findings": cloud_owns,
				"in_scope": 1,
			}
		).insert(ignore_permissions=True)
		apps_created.append(name)

	frappe.db.commit()
	print("Teams created:", ", ".join(teams_created) or "none")
	print("Applications created:", ", ".join(apps_created) or "none")
	print("Applications already there:", ", ".join(apps_existing) or "none")
	return {"teams_created": teams_created, "apps_created": apps_created, "apps_existing": apps_existing}
