import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.naming import make_autoname
from frappe.utils import cint

from vapt_tracker.utils import get_cloud_team


class VAPTApplication(Document):
	def before_insert(self):
		if not self.application_id:
			self.application_id = make_autoname("APP-.###")

	def validate(self):
		if cint(self.cloud_owns_application_findings):
			# keeps the "who fixes what" column consistent for special cases
			self.application_team = get_cloud_team()
		self.check_duplicate_servers()

	def check_duplicate_servers(self):
		names = [(s.server_name or "").strip().lower() for s in self.servers or []]
		dupes = {n for n in names if n and names.count(n) > 1}
		if dupes:
			frappe.throw(_("Duplicate server names: {0}").format(", ".join(sorted(dupes))))

	def on_update(self):
		self.reassign_open_findings()

	def reassign_open_findings(self):
		"""Re-apply ownership to open findings when the rule inputs change."""
		before = self.get_doc_before_save()
		if not before:
			return
		unchanged = before.application_team == self.application_team and cint(
			before.cloud_owns_application_findings
		) == cint(self.cloud_owns_application_findings)
		if unchanged:
			return

		changed = 0
		for name in frappe.get_all(
			"VAPT Finding",
			filters={"application": self.name, "status": ["!=", "Closed"]},
			pluck="name",
		):
			if frappe.get_doc("VAPT Finding", name).recompute_owner():
				changed += 1
		if changed:
			frappe.msgprint(
				_("Ownership was re-applied to {0} open finding(s). Manual overrides were kept.").format(changed),
				indicator="blue",
				alert=True,
			)
