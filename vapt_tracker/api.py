"""Whitelisted API behind the tracker page, the forms and the imports.

``bootstrap`` returns everything the tracker page needs in one call, shaped
exactly as its renderer expects, so the page code barely changes.
"""

import csv
import io

import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime, getdate, nowdate

from vapt_tracker import queries
from vapt_tracker.rules import (
	JUSTIFICATION_CATEGORIES,
	CAUSES,
	DIFFICULTIES,
	ENV_STATES,
	IMPACTS,
	RESPONSIBILITIES,
	SEVERITIES,
	STATUSES,
	VENDOR_STATUSES,
	determine_responsible_team,
)
from vapt_tracker.rules import explain_ownership as _explain
from vapt_tracker.utils import (
	current_quarter_info,
	current_user_profile,
	get_application_ownership,
	get_cloud_team,
	get_target_days,
	get_team_members,
	restricted_teams,
)

# How an assessment status appears on the applications screen
ASSESSMENT_LABEL = {
	"Planned": "Not started",
	"Assessment In Progress": "In progress",
	"Report Received": "Remediation",
	"Remediation In Progress": "Remediation",
	"Retest Pending": "Remediation",
	"Completed": "Completed",
}


def _host(name):
	return "".join(c for c in (name or "").lower() if c.isalnum())[:6]


# --------------------------------------------------------------------------
# Shapes for the tracker page
# --------------------------------------------------------------------------
def _app_rows(quarter):
	rows = frappe.get_all(
		"VAPT Application",
		filters={"in_scope": 1},
		fields=[
			"name", "application_id", "application_owner", "application_team",
			"cloud_owns_application_findings", "last_assessment_date", "next_assessment_date",
			"application_type",
		],
		order_by="application_name asc",
	)
	statuses = {
		r.application: r.status
		for r in frappe.get_all(
			"VAPT Assessment",
			filters={"quarter_label": quarter},
			fields=["application", "status"],
		)
	}
	out = []
	for r in rows:
		owner_name = (
			frappe.db.get_value("User", r.application_owner, "full_name")
			if r.application_owner
			else None
		)
		out.append(
			{
				"id": r.application_id or r.name,
				"docname": r.name,
				"name": r.name,
				"owner": owner_name or (r.application_owner or ""),
				"team": r.application_team,
				"status": ASSESSMENT_LABEL.get(statuses.get(r.name), "Not started"),
				"host": _host(r.name),
				"appType": r.application_type or "Web Application",
				"cloudOwnsApplication": bool(cint(r.cloud_owns_application_findings)),
				"lastAssessment": str(r.last_assessment_date) if r.last_assessment_date else None,
				"nextAssessment": str(r.next_assessment_date) if r.next_assessment_date else None,
			}
		)
	return out


def _finding_rows(quarter, app_index):
	filters = {}
	if quarter and quarter != "All":
		filters["assessment_quarter"] = quarter
	teams = restricted_teams()
	if teams is not None:
		if not teams:
			return []
		filters["responsible_team"] = ["in", teams]

	rows = frappe.get_all(
		"VAPT Finding",
		filters=filters,
		fields=[
			"name", "application", "finding_type", "title", "description", "recommendation",
			"affected_item", "severity", "cvss_score", "cvss_vector", "cause", "impact",
			"responsibility", "difficulty", "responsible_team", "assigned_engineer",
			"owner_overridden", "status", "vendor_status", "date_identified", "target_date",
			"closure_date", "uat_state", "uat_fixed_on", "prod_state", "prod_fixed_on",
			"vendor_finding_id", "assessment",
			"justification_category", "justification", "justification_by", "justification_on",
			"tested_environment",
		],
		order_by="creation asc",
		limit_page_length=0,
	)
	if not rows:
		return []

	names = [r.name for r in rows]
	logs = frappe.get_all(
		"VAPT Status Log",
		filters={"parent": ["in", names], "parenttype": "VAPT Finding"},
		fields=["parent", "logged_on", "user", "event", "from_value", "to_value", "remarks"],
		order_by="parent asc, idx asc",
		limit_page_length=0,
	)
	full_names = {}
	for u in {log.user for log in logs if log.user}:
		full_names[u] = frappe.db.get_value("User", u, "full_name") or u
	engineers = {}
	for u in {r.assigned_engineer for r in rows if r.assigned_engineer}:
		engineers[u] = frappe.db.get_value("User", u, "full_name") or u
	for u in {r.justification_by for r in rows if r.justification_by}:
		full_names.setdefault(u, frappe.db.get_value("User", u, "full_name") or u)

	history = {}
	for log in logs:
		when = get_datetime(log.logged_on) if log.logged_on else None
		text = log.remarks or ""
		if log.event in ("Status changed", "UAT updated", "Prod updated", "Vendor status changed"):
			text = _("{0} from {1} to {2}.").format(
				log.event, log.from_value or "-", log.to_value or "-"
			) + (f" {log.remarks}" if log.remarks else "")
		elif log.event in ("Owner changed", "Owner reassigned"):
			text = _("Owner changed from {0} to {1}.").format(
				log.from_value or "-", log.to_value or "-"
			) + (f" {_('Reason')}: {log.remarks}" if log.remarks else "")
		elif log.event in ("Justification added", "Justification updated"):
			text = f"{log.event}. {log.remarks or ''}".strip()
		elif log.event == "Justification removed":
			text = _("Justification removed.")
		elif log.event == "Created":
			text = _("Finding created.") + (f" {log.remarks}" if log.remarks else "")
		history.setdefault(log.parent, []).append(
			{
				"date": when.strftime("%Y-%m-%d") if when else "",
				"time": when.strftime("%H:%M") if when else "",
				"by": full_names.get(log.user, log.user or ""),
				"text": text,
			}
		)

	out = []
	for r in rows:
		out.append(
			{
				"id": r.name,
				"app": app_index.get(r.application, r.application),
				"appName": r.application,
				"assessment": r.assessment,
				"type": r.finding_type,
				"title": r.title,
				"desc": r.description or "",
				"rec": r.recommendation or "",
				"component": r.affected_item or "",
				"sev": r.severity,
				"cvss": flt(r.cvss_score) if r.cvss_score is not None else None,
				"cvssVector": r.cvss_vector or "",
				"cause": r.cause or "",
				"impact": r.impact or "",
				"responsibility": r.responsibility or "",
				"difficulty": r.difficulty or "",
				"team": r.responsible_team,
				"engineer": engineers.get(r.assigned_engineer, r.assigned_engineer or ""),
				"engineerUser": r.assigned_engineer or "",
				"overridden": bool(cint(r.owner_overridden)),
				"status": r.status,
				"vendorStatus": r.vendor_status or "",
				"vendorId": r.vendor_finding_id or "",
				"environment": r.tested_environment or "",
				"identified": str(r.date_identified) if r.date_identified else "",
				"target": str(r.target_date) if r.target_date else "",
				"closed": str(r.closure_date) if r.closure_date else None,
				"uat": {
					"state": r.uat_state or "Pending",
					"date": str(r.uat_fixed_on) if r.uat_fixed_on else None,
				},
				"prod": {
					"state": r.prod_state or "Pending",
					"date": str(r.prod_fixed_on) if r.prod_fixed_on else None,
				},
				"justification": (
					{
						"category": r.justification_category or "",
						"text": r.justification,
						"by": full_names.get(r.justification_by, r.justification_by or ""),
						"on": get_datetime(r.justification_on).strftime("%Y-%m-%d %H:%M") if r.justification_on else "",
					}
					if r.justification
					else None
				),
				"history": history.get(r.name, []),
			}
		)
	return out


@frappe.whitelist()
def bootstrap(quarter=None):
	"""Everything the tracker page needs, in one call."""
	if not quarter:
		quarter = current_quarter_info()["label"]
		# Nothing in the current quarter yet (for example right after loading an
		# older report)? Open on the most recent quarter that has findings.
		if not frappe.db.exists("VAPT Finding", {"assessment_quarter": quarter}):
			for q in queries.get_quarters()["quarters"]:
				if frappe.db.exists("VAPT Finding", {"assessment_quarter": q}):
					quarter = q
					break
	apps = _app_rows(quarter)
	app_index = {a["name"]: a["id"] for a in apps}

	teams = frappe.get_all(
		"Responsible Team", filters={"disabled": 0}, pluck="name", order_by="name asc"
	)
	cloud = get_cloud_team()
	teams.sort(key=lambda t: (t != cloud, t))

	engineers = {}
	for team in teams:
		members = get_team_members(team)
		engineers[team] = [
			frappe.db.get_value("User", m, "full_name") or m for m in members
		] or [_("Unassigned")]

	return {
		"asOf": nowdate(),
		"quarter": quarter,
		"quarters": queries.get_quarters(),
		"user": current_user_profile(),
		"cloudTeam": cloud,
		"teams": teams,
		"engineers": engineers,
		"apps": apps,
		"findings": _finding_rows(quarter, app_index),
		"sla": {s: get_target_days(s) for s in SEVERITIES},
		"vocab": {
			"severities": list(SEVERITIES),
			"statuses": list(STATUSES),
			"envStates": list(ENV_STATES),
			"vendorStatuses": list(VENDOR_STATUSES),
			"causes": list(CAUSES),
			"impacts": list(IMPACTS),
			"responsibilities": list(RESPONSIBILITIES),
			"difficulties": list(DIFFICULTIES),
			"justificationCategories": list(JUSTIFICATION_CATEGORIES),
		},
	}


# --------------------------------------------------------------------------
# Lookups
# --------------------------------------------------------------------------
@frappe.whitelist()
def get_quarters():
	return queries.get_quarters()


@frappe.whitelist()
def explain_ownership(application, finding_type):
	"""Used by the finding form to show who will own the finding and why."""
	info = get_application_ownership(application)
	cloud = get_cloud_team()
	return {
		"team": determine_responsible_team(finding_type, info.cloud_owns, info.team, cloud),
		"reason": _explain(finding_type, application, info.cloud_owns, info.team, cloud),
	}


@frappe.whitelist()
def get_application_servers(application):
	return frappe.db.sql_list(
		"select server_name from `tabVAPT Application Server` where parent = %s order by idx",
		application,
	)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def team_member_query(doctype, txt, searchfield, start, page_len, filters):
	"""Link-field search: users who belong to the finding's responsible team."""
	team = (filters or {}).get("team")
	params = {"txt": f"%{txt}%", "start": cint(start), "page_len": cint(page_len)}
	if team:
		params["team"] = team
		return frappe.db.sql(
			"""select u.name, u.full_name from `tabUser` u
			join `tabResponsible Team Member` m on m.user = u.name
			where m.parent = %(team)s and m.parenttype = 'Responsible Team' and u.enabled = 1
			and (u.name like %(txt)s or u.full_name like %(txt)s)
			order by u.full_name limit %(start)s, %(page_len)s""",
			params,
		)
	return frappe.db.sql(
		"""select u.name, u.full_name from `tabUser` u
		where u.enabled = 1 and u.name not in ('Administrator', 'Guest')
		and (u.name like %(txt)s or u.full_name like %(txt)s)
		order by u.full_name limit %(start)s, %(page_len)s""",
		params,
	)


# --------------------------------------------------------------------------
# Finding actions, called from the tracker page
# --------------------------------------------------------------------------
def _finding(name):
	doc = frappe.get_doc("VAPT Finding", name)
	doc.check_permission("write")
	return doc


@frappe.whitelist()
def set_status(finding, status, remark=None):
	return {"status": _finding(finding).change_status(status, remark)}


@frappe.whitelist()
def set_environment(finding, env, state, fixed_on=None):
	return _finding(finding).set_environment(env, state, fixed_on)


@frappe.whitelist()
def change_owner(finding, team, reason):
	doc = _finding(finding)
	if not (reason or "").strip():
		frappe.throw(_("A written reason is required to change the owner."))
	if team == doc.responsible_team:
		frappe.throw(_("The {0} already owns this finding.").format(team))
	doc.responsible_team = team
	doc.override_reason = reason
	doc.save()
	return {"team": doc.responsible_team, "overridden": cint(doc.owner_overridden)}


@frappe.whitelist()
def set_justification(finding, category, justification):
	_finding(finding).set_justification(category, justification)
	return {"ok": True}


@frappe.whitelist()
def clear_justification(finding):
	_finding(finding).clear_justification()
	return {"ok": True}


@frappe.whitelist()
def add_remark(finding, remark):
	_finding(finding).add_remark(remark)
	return {"ok": True}


@frappe.whitelist()
def add_finding(application, finding_type, title, severity, assessment=None, **kwargs):
	"""Create a finding from the tracker's Add form."""
	frappe.has_permission("VAPT Finding", "create", throw=True)
	if not assessment:
		quarter = current_quarter_info()["label"]
		assessment = frappe.db.get_value(
			"VAPT Assessment", {"application": application, "quarter_label": quarter}, "name"
		)
		if not assessment:
			frappe.throw(
				_("No assessment exists for {0} in {1}. Create the assessment first.").format(
					application, quarter
				)
			)
	doc = frappe.get_doc(
		{
			"doctype": "VAPT Finding",
			"assessment": assessment,
			"title": title,
			"finding_type": finding_type,
			"severity": severity,
			"affected_item": kwargs.get("affected_item") or "-",
			"description": kwargs.get("description"),
			"recommendation": kwargs.get("recommendation"),
			"cvss_score": flt(kwargs.get("cvss_score")) or None,
			"cvss_vector": kwargs.get("cvss_vector"),
			"cause": kwargs.get("cause"),
			"impact": kwargs.get("impact"),
			"date_identified": kwargs.get("date_identified") or nowdate(),
		}
	)
	doc.insert()
	return {"name": doc.name, "team": doc.responsible_team}


# --------------------------------------------------------------------------
# CSV import (all or nothing)
# --------------------------------------------------------------------------
IMPORT_REQUIRED = ("title", "finding_type", "affected_item", "severity")
IMPORT_OPTIONAL = (
	"vendor_finding_id", "description", "recommendation", "cvss_score", "cvss_vector",
	"cause", "impact", "responsibility", "difficulty", "date_identified",
	"vendor_status", "uat_state", "prod_state", "assigned_engineer",
)


@frappe.whitelist()
def import_findings(assessment, file_url):
	"""Create findings for an assessment from a CSV file.

	Owners and target dates are assigned by the normal controller rules. If any
	row is invalid nothing is saved and every error is returned.
	"""
	frappe.has_permission("VAPT Finding", "create", throw=True)
	frappe.has_permission("VAPT Assessment", "write", doc=assessment, throw=True)

	file_doc = frappe.get_doc("File", {"file_url": file_url})
	content = file_doc.get_content()
	if isinstance(content, bytes):
		content = content.decode("utf-8-sig")

	reader = csv.DictReader(io.StringIO(content))
	headers = [h.strip().lower() for h in (reader.fieldnames or [])]
	missing = [c for c in IMPORT_REQUIRED if c not in headers]
	if missing:
		frappe.throw(_("The CSV is missing these columns: {0}").format(", ".join(missing)))

	errors, created = [], []
	for line_no, raw in enumerate(reader, start=2):
		row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
		if not any(row.values()):
			continue
		try:
			finding_type = row["finding_type"].title()
			severity = row["severity"].title()
			if finding_type not in ("Application", "Server"):
				raise ValueError(_("finding_type must be Application or Server"))
			if severity not in SEVERITIES:
				raise ValueError(_("severity must be one of {0}").format(", ".join(SEVERITIES)))
			values = {
				"doctype": "VAPT Finding",
				"assessment": assessment,
				"title": row["title"],
				"finding_type": finding_type,
				"affected_item": row["affected_item"],
				"severity": severity,
			}
			for field in IMPORT_OPTIONAL:
				if row.get(field):
					values[field] = row[field]
			if row.get("cvss_score"):
				values["cvss_score"] = flt(row["cvss_score"])
			if row.get("date_identified"):
				values["date_identified"] = getdate(row["date_identified"])
			frappe.get_doc(values).insert()
			created.append(values["title"])
		except Exception as e:  # report every bad row, not just the first
			errors.append(_("Row {0}: {1}").format(line_no, str(e)))

	if errors:
		frappe.db.rollback()
		return {"created": 0, "errors": errors}
	return {"created": len(created), "errors": []}


# --------------------------------------------------------------------------
# Review data for the quarterly meeting
# --------------------------------------------------------------------------
@frappe.whitelist()
def get_review_data(quarter=None):
	quarter = quarter or current_quarter_info()["label"]
	return {
		"quarter": quarter,
		"generated_on": nowdate(),
		"kpis": queries.kpis(quarter),
		"by_status": queries.by_status(quarter),
		"by_severity": queries.by_severity(quarter),
		"teams": queries.team_summary(quarter),
		"applications": queries.application_summary(quarter),
		"attention": queries.attention(quarter),
		"trend": queries.trend(4),
	}
