"""Frappe-aware helpers for the VAPT module: settings, roles and teams.

Settings live in the site config under one key, ``vapt`` (no settings DocType):

    bench --site site1.local set-config -p vapt '{"cloud_team": "Cloud Team", "target_days": {"Critical": 15}}'

Anything left out falls back to DEFAULTS below.

Teams are Frappe's own User Group records: the group name is the team name and
its members are the team's engineers.
"""

import json

import frappe
from frappe import _
from frappe.utils import cint, getdate, nowdate

from timestamp.timestamp.vapt.rules import DEFAULT_TARGET_DAYS, quarter_info

COORDINATOR_ROLE = "VAPT Coordinator"
ENGINEER_ROLE = "VAPT Team Engineer"
MANAGER_ROLE = "VAPT Manager"
VAPT_ROLES = (COORDINATOR_ROLE, ENGINEER_ROLE, MANAGER_ROLE)
UNRESTRICTED_ROLES = {COORDINATOR_ROLE, MANAGER_ROLE, "System Manager"}

TEAM_DOCTYPE = "User Group"
TEAM_MEMBER_DOCTYPE = "User Group Member"

DEFAULTS = {
	"cloud_team": "Cloud Team",
	"target_days": dict(DEFAULT_TARGET_DAYS),
	"escalation_after_days": 7,
	"fy_start_month": 4,
	"require_evidence_for_revalidation": 0,  # no evidence upload in the tracker; the workflow does not ask for it
	"require_prod_fixed_to_close": 1,
	"comment_required_on_status_change": 0,
	"send_overdue_emails": 0,
	"reminder_days_before": 5,
}


# ---- settings (site config) --------------------------------------------------
def get_settings():
	conf = frappe.conf.get("vapt") or {}
	if isinstance(conf, str):
		try:
			conf = json.loads(conf)
		except ValueError:
			conf = {}
	out = dict(DEFAULTS)
	out.update({k: v for k, v in conf.items() if v not in (None, "")})
	days = dict(DEFAULT_TARGET_DAYS)
	days.update(conf.get("target_days") or {})
	out["target_days"] = days
	return frappe._dict(out)


def setting(key, default=None):
	value = get_settings().get(key)
	return default if value in (None, "") else value


def get_cloud_team():
	team = setting("cloud_team")
	if not team:
		frappe.throw(_("Set cloud_team in the site config key 'vapt' first."))
	return team


def get_fy_start_month():
	return cint(setting("fy_start_month")) or 4


def get_target_days(severity):
	return cint(get_settings().target_days.get(severity)) or DEFAULT_TARGET_DAYS.get(severity, 90)


def get_escalation_days():
	value = setting("escalation_after_days")
	return cint(value) if value not in (None, "") else 7


def current_quarter_info():
	return quarter_info(getdate(nowdate()), get_fy_start_month())


# ---- roles -------------------------------------------------------------------
def is_coordinator(user=None):
	roles = frappe.get_roles(user or frappe.session.user)
	return COORDINATOR_ROLE in roles or "System Manager" in roles


def require_coordinator():
	if not is_coordinator():
		frappe.throw(_("Only a VAPT Coordinator can do this."), frappe.PermissionError)


def is_manager(user=None):
	return MANAGER_ROLE in frappe.get_roles(user or frappe.session.user)


def is_unrestricted(user=None):
	"""True for users who may see every team's findings."""
	return bool(set(frappe.get_roles(user or frappe.session.user)) & UNRESTRICTED_ROLES)


def can_close_findings(user=None):
	"""Roles that may close: the coordinator (admin) and VAPT Managers (the SDLs).

	A manager closes only the findings of their own applications; that is
	checked per finding by can_edit_finding (row-level write permission)."""
	return bool({COORDINATOR_ROLE, MANAGER_ROLE, "System Manager"} & set(frappe.get_roles(user or frappe.session.user)))


def is_manager_only(user=None):
	"""A VAPT Manager who is not also a coordinator or System Manager."""
	return is_manager(user) and not is_coordinator(user)


def is_sdl_of(application, responsible_team, user=None, owners=None):
	"""True when the user is one of the finding's Responsible Owners (owners.py).

	Matched on the user's full name, ignoring case, spaces and punctuation."""
	from timestamp.timestamp.vapt.owners import name_key, owner_names

	user = user or frappe.session.user
	if owners is None:
		app = frappe.db.get_value(
			"VAPT Application", application, ["application_team", "cloud_owns_application_findings"], as_dict=True
		) or frappe._dict()
		owners = owner_names(
			application, responsible_team, app.application_team, get_cloud_team(), cint(app.cloud_owns_application_findings)
		)
	me = name_key(frappe.utils.get_fullname(user))
	return bool(me) and me in {name_key(n) for n in owners}


def can_edit_finding(application, responsible_team, user=None, owners=None):
	"""Whether the user may change this finding.

	Coordinator / System Manager: every finding. VAPT Manager: findings of the
	applications they own (they still see all). Engineer: their team's findings."""
	user = user or frappe.session.user
	if is_coordinator(user):
		return True
	roles = set(frappe.get_roles(user))
	if MANAGER_ROLE in roles and is_sdl_of(application, responsible_team, user, owners):
		return True
	return ENGINEER_ROLE in roles and bool(responsible_team) and responsible_team in get_user_teams(user)


def can_write_findings(user=None):
	"""Managers are read-only; coordinators and engineers may update."""
	roles = set(frappe.get_roles(user or frappe.session.user))
	if {"System Manager", COORDINATOR_ROLE} & roles:
		return True
	return ENGINEER_ROLE in roles


# ---- teams (User Group) ------------------------------------------------------
def get_all_teams():
	return frappe.get_all(TEAM_DOCTYPE, pluck="name", order_by="name asc")


def get_user_teams(user=None):
	user = user or frappe.session.user
	return frappe.db.sql_list(
		f"""select m.parent from `tab{TEAM_MEMBER_DOCTYPE}` m
		where m.user = %s and m.parenttype = %s""",
		(user, TEAM_DOCTYPE),
	)


def get_team_members(team):
	return frappe.db.sql_list(
		f"""select m.user from `tab{TEAM_MEMBER_DOCTYPE}` m
		where m.parent = %s and m.parenttype = %s order by m.idx""",
		(team, TEAM_DOCTYPE),
	)


def restricted_teams(user=None):
	"""None when the user may see everything, otherwise their team names."""
	user = user or frappe.session.user
	return None if is_unrestricted(user) else get_user_teams(user)


def get_application_ownership(application):
	"""Fresh (uncached) ownership settings for an application."""
	row = frappe.db.get_value(
		"VAPT Application",
		application,
		["application_team", "cloud_owns_application_findings"],
		as_dict=True,
	)
	if not row:
		frappe.throw(_("Application {0} was not found.").format(application))
	return frappe._dict(team=row.application_team, cloud_owns=cint(row.cloud_owns_application_findings))


def current_user_profile():
	"""Who is signed in, for the dashboard header."""
	user = frappe.session.user
	roles = set(frappe.get_roles(user))
	if "System Manager" in roles or COORDINATOR_ROLE in roles:
		role = COORDINATOR_ROLE
	elif MANAGER_ROLE in roles:
		role = MANAGER_ROLE
	elif ENGINEER_ROLE in roles:
		role = ENGINEER_ROLE
	else:
		role = _("No VAPT role")
	teams = get_user_teams(user)
	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"role": role,
		"teams": teams,
		"team": teams[0] if teams else None,
		"can_write": can_write_findings(user),
		"can_close": can_close_findings(user),
		"can_override_owner": is_coordinator(user),
		"can_add": is_coordinator(user),
		"restricted": restricted_teams(user) is not None,
	}


# ---- JSON fields (instances, references, status_log) -------------------------
def load_json(value):
	"""A JSON field as a Python list, whatever form Frappe hands it over in."""
	if not value:
		return []
	if isinstance(value, (list, dict)):
		return value
	try:
		return json.loads(value) or []
	except (TypeError, ValueError):
		return []


def dump_json(value):
	return json.dumps(value or [], default=str, ensure_ascii=False)


def parse_lines(text):
	"""Non-empty, stripped lines of a Small Text field."""
	return [line.strip() for line in (text or "").splitlines() if line.strip()]


def parse_servers(text):
	"""Servers field ("name | ip | environment | os" per line) as dicts."""
	out = []
	for line in parse_lines(text):
		parts = [p.strip() for p in line.split("|")] + ["", "", ""]
		out.append(
			{"server_name": parts[0], "ip_address": parts[1], "environment": parts[2], "operating_system": parts[3]}
		)
	return out
