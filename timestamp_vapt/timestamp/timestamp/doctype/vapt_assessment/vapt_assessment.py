# Copyright (c) 2026, Sentinel and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, cint, getdate, nowdate

from timestamp.timestamp.vapt.rules import completion_percent, quarter_info
from timestamp.timestamp.vapt.utils import get_fy_start_month

NEEDS_REPORT = ("Report Received", "Remediation In Progress", "Retest Pending", "Completed")


class VAPTAssessment(Document):
	def validate(self):
		self.set_quarter()
		self.validate_dates()
		if not frappe.flags.in_import:
			self.validate_status()
		self.is_delayed = int(
			self.status == "Planned" and getdate(self.planned_start_date) < getdate(nowdate())
		)

	def on_update(self):
		sync_application_dates(self.application)

	def after_delete(self):
		sync_application_dates(self.application)

	# ------------------------------------------------------------------
	def set_quarter(self):
		on = getdate(self.planned_start_date or self.start_date or nowdate())
		q = quarter_info(on, get_fy_start_month())
		self.quarter = q["quarter"]
		self.financial_year = q["financial_year"]
		self.quarter_label = q["label"]
		self.quarter_order = q["order"]
		self.quarter_start = q["start"]
		self.quarter_end = q["end"]

		duplicate = frappe.db.exists(
			"VAPT Assessment",
			{
				"application": self.application,
				"quarter_label": self.quarter_label,
				"name": ["!=", self.name or ""],
			},
		)
		if duplicate:
			frappe.msgprint(
				_("{0} already has an assessment for {1} ({2}). Continue only if this is a separate assessment.").format(
					self.application, self.quarter_label, duplicate
				),
				indicator="orange",
				alert=True,
			)

	def validate_dates(self):
		if self.start_date and self.completion_date and getdate(self.completion_date) < getdate(self.start_date):
			frappe.throw(_("Completion date cannot be before the start date."))

	def validate_status(self):
		if self.status in NEEDS_REPORT and not self.report:
			frappe.throw(_("Attach the VAPT report before moving to {0}.").format(_(self.status)))
		if self.status != "Planned" and not self.start_date:
			self.start_date = nowdate()
		if self.status in NEEDS_REPORT and not self.completion_date:
			self.completion_date = nowdate()
		if self.status == "Completed" and not self.is_new():
			open_count = frappe.db.count("VAPT Finding", {"assessment": self.name, "status": ["!=", "Closed"]})
			if open_count:
				frappe.throw(
					_("{0} finding(s) are still open. Close them before completing this assessment.").format(open_count)
				)


# ----------------------------------------------------------------------
def update_assessment_counts(assessment):
	"""Recount an assessment's findings. Called from the finding controller."""
	if not assessment or not frappe.db.exists("VAPT Assessment", assessment):
		return
	row = frappe.db.sql(
		"""select count(*) as total,
			coalesce(sum(status != 'Closed'), 0) as open_count,
			coalesce(sum(status = 'Closed'), 0) as closed_count,
			coalesce(sum(severity in ('Critical','High')), 0) as ch
		from `tabVAPT Finding` where assessment = %s""",
		assessment,
		as_dict=True,
	)[0]
	total, closed = cint(row.total), cint(row.closed_count)
	frappe.db.set_value(
		"VAPT Assessment",
		assessment,
		{
			"findings_identified": total,
			"open_findings": cint(row.open_count),
			"closed_findings": closed,
			"critical_high": cint(row.ch),
			"completion_pct": completion_percent(closed, total),
		},
		update_modified=False,
	)


def sync_application_dates(application):
	"""Keep the application's last and next assessment dates up to date."""
	if not application or not frappe.db.exists("VAPT Application", application):
		return
	last = frappe.db.sql(
		"select max(completion_date) from `tabVAPT Assessment` where application = %s", application
	)[0][0]
	if not last:
		return
	values = {"last_assessment_date": last}
	next_date = frappe.db.get_value("VAPT Application", application, "next_assessment_date")
	if not next_date or getdate(next_date) <= getdate(last):
		values["next_assessment_date"] = add_months(last, 3)
	frappe.db.set_value("VAPT Application", application, values, update_modified=False)
