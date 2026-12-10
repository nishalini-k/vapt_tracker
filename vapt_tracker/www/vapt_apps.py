import frappe

from vapt_tracker.auth import VAPT_ROLES

no_cache = 1


def get_context(context):
    user = frappe.session.user
    if user == "Guest":
        target = "/login"
    elif set(frappe.get_roles(user)) & VAPT_ROLES:
        target = "/vapt"
    else:
        target = "/app"
    frappe.local.flags.redirect_location = target
    raise frappe.Redirect
