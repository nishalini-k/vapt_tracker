import frappe
from frappe import _
from frappe.model.document import Document

DAY_FIELDS = ("critical_days", "high_days", "medium_days", "low_days", "informational_days")


class VAPTSettings(Document):
	def validate(self):
		for field in DAY_FIELDS:
			if (self.get(field) or 0) <= 0:
				frappe.throw(_("{0} must be greater than zero.").format(self.meta.get_label(field)))
		if not 1 <= (self.fy_start_month or 4) <= 12:
			frappe.throw(_("Financial year start month must be between 1 and 12."))
		if (self.escalation_after_days or 0) < 0:
			frappe.throw(_("Escalation days cannot be negative."))
