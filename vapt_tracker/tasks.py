"""Scheduled jobs, registered in hooks.py."""

import frappe
from frappe import _
from frappe.utils import add_days, escape_html, get_url_to_form, getdate, nowdate
from frappe.utils.user import get_users_with_role

from vapt_tracker.rules import compute_flags
from vapt_tracker.utils import MANAGER_ROLE, get_escalation_days


def refresh_flags():
	"""Recompute overdue / days remaining / escalation for every open finding.

	The flags are also set whenever a finding is saved; this keeps them correct
	for findings nobody touched today.
	"""
	today = getdate(nowdate())
	esc = get_escalation_days()
	rows = frappe.get_all(
		"VAPT Finding",
		fields=[
			"name", "status", "severity", "target_date",
			"is_overdue", "days_remaining", "needs_escalation",
		],
		filters={"status": ["!=", "Closed"]},
	)
	changed = 0
	for r in rows:
		if not r.target_date:
			continue
		flags = compute_flags(r.status, r.severity, getdate(r.target_date), today, esc)
		if (
			flags["is_overdue"] != (r.is_overdue or 0)
			or flags["days_remaining"] != (r.days_remaining or 0)
			or flags["needs_escalation"] != (r.needs_escalation or 0)
		):
			frappe.db.set_value("VAPT Finding", r.name, flags, update_modified=False)
			changed += 1

	frappe.db.sql(
		"""update `tabVAPT Assessment`
		set is_delayed = (status = 'Planned' and planned_start_date < %s)""",
		nowdate(),
	)
	frappe.db.commit()
	return changed


# --------------------------------------------------------------------------
def _table(rows):
	head = "".join(
		f"<th style='text-align:left;padding:6px 10px;background:#0B2545;color:#fff'>{h}</th>"
		for h in (_("Finding"), _("Application"), _("Vulnerability"), _("Severity"),
				  _("Target date"), _("Status"))
	)
	body = ""
	for r in rows:
		link = get_url_to_form("VAPT Finding", r.name)
		body += (
			"<tr>"
			f"<td style='padding:6px 10px'><a href='{link}'>{escape_html(r.name)}</a></td>"
			f"<td style='padding:6px 10px'>{escape_html(r.application or '')}</td>"
			f"<td style='padding:6px 10px'>{escape_html(r.title or '')}</td>"
			f"<td style='padding:6px 10px'>{escape_html(r.severity or '')}</td>"
			f"<td style='padding:6px 10px'>{r.target_date}</td>"
			f"<td style='padding:6px 10px'>{escape_html(r.status or '')}</td>"
			"</tr>"
		)
	return f"<table style='border-collapse:collapse;font-size:13px'><tr>{head}</tr>{body}</table>"


def send_overdue_digest():
	"""E-mail each team its overdue and soon-due findings; escalate to managers."""
	if not frappe.db.get_single_value("VAPT Settings", "send_overdue_emails"):
		return

	today = getdate(nowdate())
	lead = int(frappe.db.get_single_value("VAPT Settings", "reminder_days_before") or 5)
	soon = add_days(today, lead)

	findings = frappe.get_all(
		"VAPT Finding",
		fields=[
			"name", "title", "application", "severity", "status",
			"target_date", "responsible_team", "needs_escalation",
		],
		filters={"status": ["!=", "Closed"], "target_date": ["<=", soon]},
		order_by="target_date asc",
	)

	by_team = {}
	for f in findings:
		by_team.setdefault(f.responsible_team, []).append(f)

	for team, rows in by_team.items():
		recipients = set(
			frappe.db.sql_list(
				"""select user from `tabResponsible Team Member`
				where parent = %s and parenttype = 'Responsible Team'""",
				team,
			)
		)
		team_email = frappe.db.get_value("Responsible Team", team, "team_email")
		if team_email:
			recipients.add(team_email)
		if not recipients:
			continue
		overdue = [r for r in rows if getdate(r.target_date) < today]
		frappe.sendmail(
			recipients=list(recipients),
			subject=_("VAPT findings: {0} overdue, {1} due within {2} days").format(
				len(overdue), len(rows) - len(overdue), lead
			),
			message=f"<p>{_('Findings for {0} that need attention:').format(escape_html(team))}</p>"
					f"{_table(rows)}",
		)

	escalations = [f for f in findings if f.needs_escalation]
	managers = [u for u in get_users_with_role(MANAGER_ROLE) if u not in ("Administrator", "Guest")]
	if escalations and managers:
		frappe.sendmail(
			recipients=managers,
			subject=_("VAPT escalation: {0} findings need management attention").format(
				len(escalations)
			),
			message=f"<p>{_('These critical or high findings are overdue or reopened:')}</p>"
					f"{_table(escalations)}",
		)
