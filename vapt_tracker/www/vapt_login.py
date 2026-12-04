"""Controller for the circuit sign-in page (served at /login through a route rule).

Frappe performs the authentication; this only supplies the page context and
sends people who are already signed in straight to the tracker.
"""

import frappe

no_cache = 1
no_sitemap = 1


def get_context(context):
	# Already signed in? Go to the tracker rather than showing the form again.
	if frappe.session.user != "Guest":
		frappe.local.flags.redirect_location = "/vapt"
		raise frappe.Redirect

	context.no_cache = 1
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.vapt_home = "/vapt"
	# A short line shown in the status chip, for example after signing out.
	notice = frappe.form_dict.get("notice") or ""
	context.vapt_notice = {"signed-out": "Signed out"}.get(notice, "")
	return context
