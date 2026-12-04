"""Frappe-aware helpers shared by controllers, reports, pages and jobs."""

import frappe
from frappe import _
from frappe.utils import cint, getdate, nowdate

from vapt_tracker.rules import DEFAULT_TARGET_DAYS, quarter_info

COORDINATOR_ROLE = "VAPT Coordinator"
ENGINEER_ROLE = "VAPT Team Engineer"
MANAGER_ROLE = "VAPT Manager"
UNRESTRICTED_ROLES = {COORDINATOR_ROLE, MANAGER_ROLE, "System Manager"}


# ---- settings --------------------------------------------------------------
def get_cloud_team():
	team = frappe.db.get_single_value("VAPT Settings", "cloud_team")
	if not team:
		frappe.throw(_("Set the Cloud Team in VAPT Settings first."))
	return team


def get_fy_start_month():
	return cint(frappe.db.get_single_value("VAPT Settings", "fy_start_month")) or 4


def get_target_days(severity):
	field = severity.lower().replace(" ", "_") + "_days"
	value = cint(frappe.db.get_single_value("VAPT Settings", field))
	return value or DEFAULT_TARGET_DAYS.get(severity, 90)


def get_escalation_days():
	value = frappe.db.get_single_value("VAPT Settings", "escalation_after_days")
	return cint(value) if value not in (None, "") else 7


def current_quarter_info():
	return quarter_info(getdate(nowdate()), get_fy_start_month())


# ---- roles -----------------------------------------------------------------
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


def can_write_findings(user=None):
	"""Managers are read-only; coordinators and engineers may update."""
	roles = set(frappe.get_roles(user or frappe.session.user))
	if {"System Manager", COORDINATOR_ROLE} & roles:
		return True
	return ENGINEER_ROLE in roles


# ---- teams -----------------------------------------------------------------
def get_user_teams(user=None):
	user = user or frappe.session.user
	return frappe.db.sql_list(
		"""
		select m.parent
		from `tabResponsible Team Member` m
		join `tabResponsible Team` t on t.name = m.parent
		where m.user = %s and m.parenttype = 'Responsible Team' and t.disabled = 0
		""",
		user,
	)


def get_team_members(team):
	return frappe.db.sql_list(
		"""select m.user from `tabResponsible Team Member` m
		where m.parent = %s and m.parenttype = 'Responsible Team'""",
		team,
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
	return frappe._dict(
		team=row.application_team, cloud_owns=cint(row.cloud_owns_application_findings)
	)


def current_user_profile():
	"""Who is signed in, for the tracker page header."""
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
		"can_close": is_coordinator(user),
		"can_override_owner": is_coordinator(user),
		"can_add": is_coordinator(user),
		"restricted": restricted_teams(user) is not None,
	}
