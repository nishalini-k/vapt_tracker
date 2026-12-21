"""Responsible owners: the one place to change who owns each application.

The ownership RULE (which team owns a finding) is unchanged and lives in
rules.determine_responsible_team. This file only decides which NAMES are shown
as the "Responsible Owner" for that team:

- Application-level finding  -> the application's owners below.
- Server-level finding       -> CLOUD_OWNERS (the Cloud Team owns it).
- Temenos (cloud_owns_application_findings = 1): the Cloud Team owns both kinds,
  and both show Temenos's own owners below.

To change an owner: edit the lists here, push, pull on the server, copy this
file and run `bench restart`. No migrate is needed.
"""

import re

# Application -> owners. Always a list, so an application can have several.
APP_OWNERS = {
	"Temenos (Transact Explorer)": ["Srinivasa Rao Marisetti", "Sandeep Kumar Reddy"],
	"CGRM": ["Ajay Arjun"],
	"Finpage IL": ["Vandana Darak"],
	"LOS": ["Ajay Arjun"],
	"LOS CT": ["Ajay Arjun"],
	"Scienaptic": ["Ajay Arjun"],
	"Svatantra Website": ["Ajay Arjun"],
	"Sampark": ["Ajay Arjun"],
	"Sparc": ["Ajay Arjun"],
	"Field 360": ["Ajay Arjun"],
	"Audit": ["Amrutha Krupavani"],
	"Audit CT": ["Amrutha Krupavani"],
	"Fast Collect": ["Vandana Darak"],
	"Dice": ["Katta Eswarsatwik"],
	"Expenzing": ["Katta Eswarsatwik"],
	"Accessguard": ["Ankita Wagh"],
	"Prism": ["Vishnu S"],
}

# Owners of server-level findings for every application except Temenos.
CLOUD_OWNERS = ["Sandeep Kumar Reddy"]

# Names that already exist on the server for the same application.
# ("Audit - CT" needs no entry: names are compared ignoring case, spaces and hyphens.)
ALIASES = {
	"Transact Explorer": "Temenos (Transact Explorer)",
	"Customer Grievance Redressal Management System (CGRM)": "CGRM",
	"Finpay IL": "Finpage IL",
}


def name_key(name):
	"""Compare application names ignoring case, spaces and punctuation."""
	return re.sub(r"[^a-z0-9]", "", (name or "").lower())


_BY_KEY = {name_key(app): owners for app, owners in APP_OWNERS.items()}
for _alias, _app in ALIASES.items():
	_BY_KEY[name_key(_alias)] = APP_OWNERS[_app]


def same_application_keys(name):
	"""Every key that means the same application as ``name`` (itself plus aliases)."""
	keys = {name_key(name)}
	for alias, app in ALIASES.items():
		if name_key(alias) in keys or name_key(app) in keys:
			keys |= {name_key(alias), name_key(app)}
	return keys


def owners_for_application(application):
	return list(_BY_KEY.get(name_key(application), []))


def owner_names(application, responsible_team, application_team, cloud_team, cloud_owns):
	"""Names to show as the Responsible Owner of a finding.

	Falls back to the team name when no owner is known (for example after a
	coordinator moved the finding to some other team).
	"""
	if responsible_team and responsible_team == cloud_team:
		names = owners_for_application(application) if cloud_owns else list(CLOUD_OWNERS)
	elif responsible_team and responsible_team == application_team:
		names = owners_for_application(application)
	else:
		names = []
	return names or ([responsible_team] if responsible_team else [])
