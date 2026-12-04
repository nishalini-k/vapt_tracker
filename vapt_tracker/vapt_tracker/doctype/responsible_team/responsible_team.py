import frappe
from frappe import _
from frappe.model.document import Document


class ResponsibleTeam(Document):
	def validate(self):
		self.remove_duplicate_members()
		self.protect_cloud_team()

	def remove_duplicate_members(self):
		seen = set()
		for row in list(self.members or []):
			if row.user in seen:
				self.remove(row)
			seen.add(row.user)

	def protect_cloud_team(self):
		cloud = frappe.db.get_single_value("VAPT Settings", "cloud_team")
		if self.disabled and cloud and self.name == cloud:
			frappe.throw(_("The Cloud Team set in VAPT Settings cannot be disabled."))
