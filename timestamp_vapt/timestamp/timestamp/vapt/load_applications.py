"""Create the VAPT applications and their owning teams.

Run (safe to repeat; existing records are left as they are):

    bench --site site1.local execute timestamp.timestamp.vapt.load_applications.run

- Adds only applications that are missing. Names are matched ignoring case,
  spaces and hyphens, plus the aliases in owners.py ("Transact Explorer" is
  Temenos (Transact Explorer), the long CGRM name is CGRM), so nothing is
  duplicated. Existing applications and their findings are never changed.
- Teams are User Groups. Missing ones are created empty: add their members
  afterwards from the User Group form (User Group list > open the team).
- Responsible owner names are not stored here; they come from owners.py.
"""

import frappe

from timestamp.timestamp.vapt.owners import name_key, same_application_keys
from timestamp.timestamp.vapt.utils import TEAM_DOCTYPE, get_cloud_team

# (application name, owning team, cloud team owns application findings too)
APPLICATIONS = [
	("Audit", "Audit Team", 0),
	("Audit - CT", "Audit Team", 0),
	("Customer Grievance Redressal Management System (CGRM)", "Grievance Team", 0),
	("Fast Collect", "Collections Team", 0),
	("Sparc", "Sparc Team", 0),
	("Transact Explorer", "Cloud Team", 1),
	("Finpage IL", "Finpage IL Team", 0),
	("LOS", "LOS Team", 0),
	("LOS CT", "LOS Team", 0),
	("Scienaptic", "Scienaptic Team", 0),
	("Svatantra Website", "Svatantra Website Team", 0),
	("Sampark", "Sampark Team", 0),
	("Dice", "Dice Team", 0),
	("Expenzing", "Expenzing Team", 0),
	("Field 360", "Field 360 Team", 0),
	("Accessguard", "Accessguard Team", 0),
	("Prism", "Prism Team", 0),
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
	cloud = get_cloud_team()  # fails early with a clear message if the setting is wrong
	teams_created, apps_created, apps_existing = [], [], []

	# key -> existing application name, so "Fast collect" finds "Fast Collect"
	existing = {}
	for app in frappe.get_all("VAPT Application", pluck="name"):
		for k in same_application_keys(app):
			existing.setdefault(k, app)

	for name, team, cloud_owns in APPLICATIONS:
		if name_key(name) in existing:
			apps_existing.append(existing[name_key(name)])
			continue
		if team == "Cloud Team":
			team = cloud
		if ensure_team(team):
			teams_created.append(team)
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
		for k in same_application_keys(name):
			existing.setdefault(k, name)

	frappe.db.commit()
	print("Teams created:", ", ".join(teams_created) or "none")
	print("Applications created:", ", ".join(apps_created) or "none")
	print("Applications already there:", ", ".join(apps_existing) or "none")
	return {"teams_created": teams_created, "apps_created": apps_created, "apps_existing": apps_existing}
