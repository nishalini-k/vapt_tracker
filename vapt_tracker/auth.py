"""Session hooks.

After a successful login Frappe decides where to send the person. VAPT users
who are not system managers go straight to the tracker instead of the desk.
"""

import frappe

from vapt_tracker.utils import COORDINATOR_ROLE, ENGINEER_ROLE, MANAGER_ROLE

VAPT_ROLES = {COORDINATOR_ROLE, ENGINEER_ROLE, MANAGER_ROLE}


def on_session_creation(login_manager=None):
	"""Send VAPT users to /vapt after login, unless they asked for somewhere else."""
	try:
		if frappe.session.user == "Guest":
			return
		roles = set(frappe.get_roles(frappe.session.user))
		if not (roles & VAPT_ROLES):
			return
		# Respect an explicit redirect the login form asked for.
		redirect = frappe.local.form_dict.get("redirect-to") if frappe.local.form_dict else None
		if redirect:
			return
		frappe.local.response["home_page"] = "/vapt"
	except Exception:
		# Never let a redirect preference break someone's login.
		frappe.log_error(title="VAPT Tracker: on_session_creation")
