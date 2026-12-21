# Copyright (c) 2026, Sentinel and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model import no_value_fields
from frappe.model.document import Document
from frappe.utils import add_days, cint, flt, get_datetime, getdate, now_datetime, nowdate

from timestamp.timestamp.vapt.rules import (
	ALLOWED_MOVES,
	COORDINATOR_ONLY_STATUSES,
	MANAGER_ONLY_STATUSES,
	STATUSES,
	can_close,
	check_justification,
	compute_flags,
	determine_responsible_team,
	explain_ownership,
	parse_cvss_vector,
	severity_from_cvss,
)
from timestamp.timestamp.vapt.workflow import active_workflow, blocked_reason
from timestamp.timestamp.vapt.utils import (
	dump_json,
	get_application_ownership,
	get_cloud_team,
	get_escalation_days,
	get_target_days,
	get_team_members,
	get_user_teams,
	can_close_findings,
	can_write_findings,
	is_coordinator,
	is_manager,
	is_unrestricted,
	load_json,
	require_coordinator,
	setting,
)

JSON_FIELDS = ("instances", "finding_references", "status_log")


def _same_value(a, b, fieldtype):
	"""Whether a field is unchanged, ignoring how the form sent it (5 or 5.0, a date or its text)."""
	if fieldtype in ("Float", "Currency", "Percent"):
		return flt(a) == flt(b)
	if fieldtype in ("Int", "Check"):
		return cint(a) == cint(b)
	if not a or not b:
		return not a and not b
	if fieldtype == "Date":
		return getdate(a) == getdate(b)
	if fieldtype == "Datetime":
		return get_datetime(a).replace(microsecond=0) == get_datetime(b).replace(microsecond=0)
	return str(a) == str(b)


class VAPTFinding(Document):
	# ------------------------------------------------------------------
	# Lifecycle
	# ------------------------------------------------------------------
	def validate(self):
		self.normalise_json_fields()
		self.limit_manager_to_closing()
		self.load_context()
		self.validate_cvss()
		self.apply_ownership()
		self.set_target_date()
		self.validate_status_flow()
		self.sync_environments()
		self.set_flags()
		self.last_updated_by_user = frappe.utils.get_fullname(frappe.session.user)
		self.normalise_json_fields()

	def on_update(self):
		self.sync_assessment_counts()

	def after_delete(self):
		self.sync_assessment_counts()

	def normalise_json_fields(self):
		"""Store the JSON fields as text, whatever the caller passed in."""
		for field in JSON_FIELDS:
			value = self.get(field)
			if not isinstance(value, str):
				self.set(field, dump_json(value))

	# ------------------------------------------------------------------
	# Context copied from the assessment
	# ------------------------------------------------------------------
	def load_context(self):
		row = frappe.db.get_value(
			"VAPT Assessment",
			self.assessment,
			["application", "quarter_label", "financial_year"],
			as_dict=True,
		)
		if not row:
			frappe.throw(_("Assessment {0} was not found.").format(self.assessment))
		self.application = row.application
		self.assessment_quarter = row.quarter_label
		self.financial_year = row.financial_year

	def validate_cvss(self):
		if self.cvss_vector and not parse_cvss_vector(self.cvss_vector):
			frappe.msgprint(
				_("The CVSS vector does not look like a CVSS:3.x string. It has been saved as typed."),
				indicator="orange",
				alert=True,
			)
		if self.cvss_score in (None, ""):
			return
		score = flt(self.cvss_score)
		if not 0 <= score <= 10:
			frappe.throw(_("CVSS score must be between 0 and 10."))
		band = severity_from_cvss(score)
		if band and band != self.severity:
			frappe.msgprint(
				_("A CVSS score of {0} is normally {1}, but severity is set to {2}.").format(
					score, band, self.severity
				),
				indicator="orange",
				alert=True,
			)

	# ------------------------------------------------------------------
	# Ownership
	# ------------------------------------------------------------------
	def expected_team(self):
		info = get_application_ownership(self.application)
		return determine_responsible_team(self.finding_type, info.cloud_owns, info.team, get_cloud_team())

	def ownership_reason(self):
		info = get_application_ownership(self.application)
		return explain_ownership(
			self.finding_type, self.application, info.cloud_owns, info.team, get_cloud_team()
		)

	def log(self, event, from_value=None, to_value=None, remarks=None):
		"""Add one row to the history (a JSON list on the finding)."""
		history = load_json(self.status_log)
		history.append(
			{
				"logged_on": str(now_datetime()),
				"user": frappe.session.user,
				"event": event,
				"from_value": from_value,
				"to_value": to_value,
				"remarks": remarks,
			}
		)
		self.status_log = dump_json(history)

	def apply_ownership(self):
		expected = self.expected_team()
		before = self.get_doc_before_save()
		is_new = before is None
		context_changed = (not is_new) and (
			before.application != self.application or before.finding_type != self.finding_type
		)
		self.auto_assigned_team = expected

		if self.flags.get("owner_recomputed"):
			pass  # recompute_owner() already set the team and wrote the log row
		elif is_new:
			wanted = self.responsible_team
			if wanted and wanted != expected and (self.override_reason or "").strip():
				require_coordinator()
				self.log("Owner changed", expected, wanted, self.override_reason)
			else:
				self.responsible_team = expected
				self.override_reason = None
				self.log("Created", None, expected, self.ownership_reason())
		elif context_changed or not self.responsible_team:
			previous = before.responsible_team
			self.responsible_team = expected
			self.override_reason = None
			self.log("Owner reassigned", previous, expected, _("Application or finding type changed."))
		elif before.responsible_team != self.responsible_team:
			if self.responsible_team == expected:
				self.override_reason = None
				self.log("Owner changed", before.responsible_team, expected, _("Back to the rule-based team."))
			else:
				require_coordinator()
				if not (self.override_reason or "").strip():
					frappe.throw(_("Enter a reason for changing the responsible team."))
				self.log("Owner changed", before.responsible_team, self.responsible_team, self.override_reason)

		self.owner_overridden = cint(self.responsible_team != expected)
		if not self.owner_overridden:
			self.override_reason = None

		# an engineer from the old team should not stay assigned to the new team
		if before and before.responsible_team != self.responsible_team and self.assigned_engineer:
			if self.assigned_engineer not in get_team_members(self.responsible_team):
				self.assigned_engineer = None

	def recompute_owner(self):
		"""Re-apply the rules after the application's ownership settings changed.

		Returns True when the responsible team changed. Manual overrides are kept.
		"""
		expected = self.expected_team()
		if self.owner_overridden or self.responsible_team == expected:
			self.db_set(
				{
					"auto_assigned_team": expected,
					"owner_overridden": cint(self.responsible_team != expected),
				},
				update_modified=False,
			)
			return False
		previous = self.responsible_team
		self.responsible_team = expected
		self.log("Owner reassigned", previous, expected, _("Application ownership settings changed."))
		self.flags.owner_recomputed = True
		self.flags.ignore_permissions = True
		self.save()
		return True

	# ------------------------------------------------------------------
	# Dates, status, environments
	# ------------------------------------------------------------------
	def set_target_date(self):
		if not self.date_identified:
			self.date_identified = nowdate()
		before = self.get_doc_before_save()
		severity_changed = before is not None and before.severity != self.severity
		identified_changed = before is not None and str(before.date_identified) != str(self.date_identified)
		target_untouched = before is not None and str(before.target_date) == str(self.target_date)
		# recalculate when severity or the identified date changed, unless the target was edited too
		if not self.target_date or ((severity_changed or identified_changed) and target_untouched):
			self.target_date = add_days(self.date_identified, get_target_days(self.severity))
		if getdate(self.target_date) < getdate(self.date_identified):
			frappe.throw(_("Target date cannot be before the date identified."))

	def has_evidence(self):
		"""Evidence is any file attached to this finding."""
		if self.is_new():
			return False
		return bool(
			frappe.db.count("File", {"attached_to_doctype": self.doctype, "attached_to_name": self.name})
		)

	def validate_status_flow(self):
		before = self.get_doc_before_save()
		old = before.status if before else None
		new = self.status
		if new not in STATUSES:
			frappe.throw(_("Unknown status {0}.").format(new))

		skip = frappe.flags.in_import or frappe.flags.in_install or frappe.flags.in_patch
		if not skip and old != new:
			if active_workflow():
				# The allowed moves, who may make them and their conditions come from
				# the Frappe Workflow "VAPT Finding Status" (vapt/workflow.py), which
				# Frappe enforces on save. This only turns a refused move into a clear
				# message before Frappe's generic one.
				reason = blocked_reason(before, new) if before else None
				if reason:
					frappe.throw(reason, frappe.PermissionError)
			else:
				self.check_builtin_status_rules(old, new)
			if cint(setting("comment_required_on_status_change", 0)) and not (self.status_remark() or "").strip():
				frappe.throw(_("Add a remark explaining this status change."))
			self.log("Status changed", old, new, self.status_remark())

		if new == "Reopened" and old != "Reopened":
			# a reopened finding has to go through both environments again
			self.uat_state, self.uat_fixed_on = "Pending", None
			self.prod_state, self.prod_fixed_on = "Pending", None

		if new == "Closed":
			self.closure_date = self.closure_date or nowdate()
		else:
			self.closure_date = None

	def limit_manager_to_closing(self):
		"""A VAPT Manager (an application SDL) may close findings and nothing else.

		Managers have write permission only so that a close can be saved. A user who
		is also a coordinator or an engineer is not limited here."""
		if frappe.flags.in_import or frappe.flags.in_install or frappe.flags.in_patch:
			return
		if not is_manager() or can_write_findings():
			return
		before = self.get_doc_before_save()
		only_close = _("A VAPT Manager can only close findings. Other changes are made by the owning team or the coordinator.")
		if not before or self.status != "Closed" or before.status == "Closed":
			frappe.throw(only_close, frappe.PermissionError)
		skip = set(JSON_FIELDS) | {"status", "closure_date", "last_updated_by_user"}
		for df in self.meta.get("fields"):
			if df.fieldtype in no_value_fields or df.fieldname in skip:
				continue
			if not _same_value(self.get(df.fieldname), before.get(df.fieldname), df.fieldtype):
				frappe.throw(
					_("A VAPT Manager can only close findings, so {0} cannot be changed.").format(_(df.label or df.fieldname)),
					frappe.PermissionError,
				)

	def check_builtin_status_rules(self, old, new):
		"""Fallback rules, used only while the workflow is missing or switched off."""
		if old and (old, new) not in ALLOWED_MOVES:
			frappe.throw(
				_("A finding cannot move from {0} to {1}. The flow is Open, Moved to revalidation, then Closed or Reopened, and Reopened to Closed.").format(
					_(old), _(new)
				)
			)
		if new in MANAGER_ONLY_STATUSES and not can_close_findings():
			frappe.throw(
				_("Only a VAPT Manager (the application's SDL) can close a finding. Move it to revalidation and the SDL will close it."),
				frappe.PermissionError,
			)
		if new in COORDINATOR_ONLY_STATUSES and not is_coordinator():
			frappe.throw(
				_("Only a VAPT Coordinator can set a finding to {0}.").format(_(new)),
				frappe.PermissionError,
			)
		if new == "Moved to revalidation" and cint(setting("require_evidence_for_revalidation", 0)) and not self.has_evidence():
			frappe.throw(_("Attach evidence of the fix to the finding before moving to revalidation."))
		if new == "Closed" and cint(setting("require_prod_fixed_to_close", 1)) and not can_close(self.prod_state):
			frappe.throw(_("Set Prod to Fixed or N/A before closing."))

	def status_remark(self):
		return self.flags.get("status_remark") or frappe.flags.get("vapt_status_remark")

	def sync_environments(self):
		"""Keep the fixed dates consistent with the states, and log changes."""
		before = self.get_doc_before_save()
		for env in ("uat", "prod"):
			state_field, date_field = f"{env}_state", f"{env}_fixed_on"
			state = self.get(state_field)
			if state == "Fixed" and not self.get(date_field):
				self.set(date_field, nowdate())
			elif state != "Fixed":
				self.set(date_field, None)
			if before and before.get(state_field) != state:
				self.log(
					"UAT updated" if env == "uat" else "Prod updated",
					before.get(state_field),
					state,
					str(self.get(date_field) or ""),
				)
		if before and before.vendor_status != self.vendor_status:
			self.log("Vendor status changed", before.vendor_status, self.vendor_status)

	def set_flags(self):
		self.update(
			compute_flags(
				self.status,
				self.severity,
				getdate(self.target_date),
				getdate(nowdate()),
				get_escalation_days(),
			)
		)

	def sync_assessment_counts(self):
		from timestamp.timestamp.doctype.vapt_assessment.vapt_assessment import update_assessment_counts

		update_assessment_counts(self.assessment)
		before = self.get_doc_before_save()
		if before and before.assessment != self.assessment:
			update_assessment_counts(before.assessment)

	# ------------------------------------------------------------------
	# Actions called from timestamp.timestamp.vapt.api
	# ------------------------------------------------------------------
	def change_status(self, status, remark=None):
		self.flags.status_remark = remark
		self.status = status
		self.save()
		return self.status

	def set_environment(self, env, state, fixed_on=None):
		env = (env or "").strip().lower()  # the tracker page sends "UAT" / "Prod"
		if env not in ("uat", "prod"):
			frappe.throw(_("Environment must be uat or prod."))
		if state not in ("Pending", "Fixed", "N/A"):
			frappe.throw(_("State must be Pending, Fixed or N/A."))
		if self.status == "Closed":
			frappe.throw(_("Reopen the finding before changing its environments."))
		self.set(f"{env}_state", state)
		if state == "Fixed" and fixed_on:
			self.set(f"{env}_fixed_on", fixed_on)
		self.save()
		return {"uat_state": self.uat_state, "prod_state": self.prod_state}

	def add_remark(self, remark):
		if not (remark or "").strip():
			frappe.throw(_("Write a remark first."))
		self.log("Comment", remarks=remark)
		self.save()
		self.add_comment("Comment", remark)

	def set_justification(self, category, text):
		problem = check_justification(category, text)
		if problem:
			frappe.throw(_(problem))
		text = text.strip()
		event = "Justification updated" if self.justification else "Justification added"
		self.justification_category = category
		self.justification = text
		self.justification_by = frappe.session.user
		self.justification_on = now_datetime()
		self.log(event, remarks=f"{category}: {text}")
		self.save()

	def clear_justification(self):
		if not self.justification:
			return
		self.log("Justification removed", remarks=self.justification_category)
		self.justification_category = None
		self.justification = None
		self.justification_by = None
		self.justification_on = None
		self.save()


# ----------------------------------------------------------------------
# Row-level security: engineers only see their own team's findings
# ----------------------------------------------------------------------
def get_permission_query_conditions(user=None):
	user = user or frappe.session.user
	if is_unrestricted(user):
		return ""
	teams = get_user_teams(user)
	if not teams:
		return "1 = 0"
	escaped = ", ".join(frappe.db.escape(t) for t in teams)
	return f"`tabVAPT Finding`.`responsible_team` in ({escaped})"


def has_permission(doc, ptype=None, user=None, debug=False):
	"""Return None to defer to role permissions, or False to deny."""
	user = user or frappe.session.user
	if is_unrestricted(user) or not doc.responsible_team:
		return None
	return None if doc.responsible_team in get_user_teams(user) else False
