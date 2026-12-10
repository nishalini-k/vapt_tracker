"""The tracker page at /vapt. Only signed-in people can see it; the data comes
from vapt_tracker.api.bootstrap, which applies the same team rules as the forms."""

import frappe

no_cache = 1
no_sitemap = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/vapt"
		raise frappe.Redirect
	context.no_cache = 1
	context.csrf_token = frappe.sessions.get_csrf_token()
	return context
