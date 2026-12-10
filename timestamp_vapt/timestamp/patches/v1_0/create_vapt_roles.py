# Runs before doctypes are synced, so the VAPT doctype permissions and the
# VAPT Dashboard page can reference these roles. Only creates missing roles.
from timestamp.timestamp.vapt.setup import ensure_roles


def execute():
	ensure_roles()
