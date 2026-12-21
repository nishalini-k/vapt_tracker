"""Whitelisted API behind the tracker page, the forms and the imports.

``bootstrap`` returns everything the tracker page needs in one call, shaped
exactly as its renderer expects, so the page code barely changes.
"""

import csv
import io

import frappe
from frappe import _
from frappe.utils import cint, flt, get_datetime, getdate, nowdate

from timestamp.timestamp.vapt import queries, report_parser
from timestamp.timestamp.vapt.owners import CLOUD_OWNERS, owner_names, owners_for_application
from timestamp.timestamp.vapt.workflow import WORKFLOW_NAME, active_workflow, moves_for
from timestamp.timestamp.vapt.rules import (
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
from timestamp.timestamp.vapt.rules import explain_ownership as _explain
from timestamp.timestamp.vapt.utils import (
	dump_json,
	get_all_teams,
	load_json,
	parse_servers,
	current_quarter_info,
	current_user_profile,
	get_application_ownership,
	get_cloud_team,
	can_close_findings,
	can_write_findings,
	is_sdl_of,
	get_target_days,
	get_team_members,
	get_user_teams,
	is_coordinator,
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
				"owners": owners_for_application(r.name),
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
			"tested_environment", "status_log",
		],
		order_by="creation asc",
		limit_page_length=0,
	)
	if not rows:
		return []

	# History is a JSON list on each finding (no separate Status Log table)
	logs = []
	for r in rows:
		for entry in load_json(r.pop("status_log", None)):
			if isinstance(entry, dict):
				logs.append(frappe._dict(entry, parent=r.name))
	full_names = {}
	for u in {log.user for log in logs if log.user}:
		full_names[u] = frappe.db.get_value("User", u, "full_name") or u
	engineers = {}
	for u in {r.assigned_engineer for r in rows if r.assigned_engineer}:
		engineers[u] = frappe.db.get_value("User", u, "full_name") or u
	for u in {r.justification_by for r in rows if r.justification_by}:
		full_names.setdefault(u, frappe.db.get_value("User", u, "full_name") or u)

	# Responsible Owner names come from owners.py, resolved from each finding's application
	cloud = get_cloud_team()
	app_info = {
		a.name: a
		for a in frappe.get_all(
			"VAPT Application", fields=["name", "application_team", "cloud_owns_application_findings"]
		)
	}

	def _owners(r):
		a = app_info.get(r.application) or frappe._dict()
		return owner_names(
			r.application, r.responsible_team, a.application_team, cloud,
			cint(a.cloud_owns_application_findings),
		)

	# Whether this user may change each finding (the page locks the rest).
	# Coordinators: all; VAPT Managers: their own applications'; engineers: their team's.
	user = frappe.session.user
	coordinator = is_coordinator(user)
	my_roles = set(frappe.get_roles(user))
	my_teams = set(get_user_teams(user))

	def _can_edit(r, owners):
		if coordinator:
			return True
		if "VAPT Manager" in my_roles and is_sdl_of(r.application, r.responsible_team, user, owners):
			return True
		return "VAPT Team Engineer" in my_roles and r.responsible_team in my_teams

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
		owners = _owners(r)
		out.append(
			{
				"id": r.name,
				"canEdit": _can_edit(r, owners),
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
				"owners": owners,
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

	teams = get_all_teams()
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
		"cloudOwners": list(CLOUD_OWNERS),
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


@frappe.whitelist()
def closed_trend():
	"""Closed findings from every quarter, for the Summary chart "Closed findings over time".

	Read-only. The page loads only one quarter's findings, so this sends the few
	fields the chart needs for every closed finding. Engineers see only their own
	teams' findings, the same as in bootstrap.
	"""
	filters = {"status": "Closed", "closure_date": ["is", "set"]}
	teams = restricted_teams()
	if teams is not None:
		if not teams:
			return []
		filters["responsible_team"] = ["in", teams]

	rows = frappe.get_all(
		"VAPT Finding",
		filters=filters,
		fields=[
			"name", "application", "finding_type", "title", "severity",
			"responsible_team", "closure_date", "assessment_quarter",
		],
		order_by="closure_date asc",
		limit_page_length=0,
	)
	if not rows:
		return []

	cloud = get_cloud_team()
	apps = {
		a.name: a
		for a in frappe.get_all(
			"VAPT Application",
			fields=["name", "application_id", "application_team", "cloud_owns_application_findings"],
		)
	}
	out = []
	for r in rows:
		a = apps.get(r.application) or frappe._dict()
		out.append(
			{
				"id": r.name,
				"app": a.application_id or r.application,
				"appName": r.application,
				"type": r.finding_type,
				"title": r.title,
				"sev": r.severity,
				"team": r.responsible_team,
				"owners": owner_names(
					r.application, r.responsible_team, a.application_team, cloud,
					cint(a.cloud_owns_application_findings),
				),
				"closed": str(r.closure_date),
				"quarter": r.assessment_quarter or "",
			}
		)
	return out


# --------------------------------------------------------------------------
# Lookups
# --------------------------------------------------------------------------
@frappe.whitelist()
def get_quarters():
	return queries.get_quarters()


@frappe.whitelist()
def get_cloud_team_name():
	"""The Cloud Team (a User Group) from the site config, for the application form."""
	return get_cloud_team()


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
	frappe.has_permission("VAPT Application", "read", doc=application, throw=True)
	text = frappe.db.get_value("VAPT Application", application, "servers")
	return [s["server_name"] for s in parse_servers(text)]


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
			join `tabUser Group Member` m on m.user = u.name
			where m.parent = %(team)s and m.parenttype = 'User Group' and u.enabled = 1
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
def status_choices(finding):
	"""The status moves the current user may make on a finding, from the workflow.

	moves is None when the workflow is not set up; the page then uses its built-in list."""
	doc = frappe.get_doc("VAPT Finding", finding)
	doc.check_permission("read")
	if not active_workflow():
		return {"status": doc.status, "workflow": None, "moves": None}
	# has_permission("write") is the per-finding rule: engineers their team's,
	# VAPT Managers (the SDLs) their own applications', coordinators all
	moves = moves_for(doc) if doc.has_permission("write") else []
	return {"status": doc.status, "workflow": WORKFLOW_NAME, "moves": moves}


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
def add_finding(application, finding_type, title, severity, assessment=None, quarter=None, **kwargs):
	"""Create a finding from the tracker's Add form.

	The finding goes into the application's assessment for the quarter selected on
	the page (today's quarter when none is given)."""
	frappe.has_permission("VAPT Finding", "create", throw=True)
	if not assessment:
		quarter = quarter or current_quarter_info()["label"]
		assessment = frappe.db.get_value(
			"VAPT Assessment", {"application": application, "quarter_label": quarter}, "name"
		)
		if not assessment:
			app_name = frappe.db.get_value("VAPT Application", application, "application_name") or application
			have = frappe.get_all(
				"VAPT Assessment", filters={"application": application}, pluck="quarter_label", order_by="quarter_label desc"
			)
			have = [q for q in dict.fromkeys(have) if q]
			if have:
				msg = _("{0} has no assessment in {1}. It has assessments in: {2}. Choose one of those quarters at the top of the page, or add an assessment for {1} first.").format(
					app_name, quarter, ", ".join(have)
				)
			else:
				msg = _("{0} has no assessment yet. Import its VAPT report or add an assessment for {1} first.").format(
					app_name, quarter
				)
			frappe.throw(msg)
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
# Report import (Security Brigade PDF): preview first, then confirm
# --------------------------------------------------------------------------
MAX_REPORT_MB = 25


def _importable_applications():
	"""Applications the current user may import a report into."""
	if not can_write_findings():
		frappe.throw(_("Your role cannot import reports."), frappe.PermissionError)
	rows = frappe.get_all(
		"VAPT Application",
		filters={"disabled": 0} if frappe.get_meta("VAPT Application").has_field("disabled") else {},
		fields=["name", "application_name", "application_team", "cloud_owns_application_findings"],
		order_by="application_name asc",
	)
	if is_coordinator():
		return rows
	teams = set(get_user_teams())
	cloud = get_cloud_team()
	return [
		r for r in rows
		if r.application_team in teams or (cint(r.cloud_owns_application_findings) and cloud in teams)
	]


def _read_report(file_url):
	"""Find the uploaded PDF, check it, and parse it. Returns (file_doc, parsed)."""
	file_doc = frappe.get_doc("File", {"file_url": file_url})
	if file_doc.owner != frappe.session.user and not is_coordinator():
		frappe.throw(_("You can only import a file you uploaded."), frappe.PermissionError)
	if not (file_doc.file_name or "").lower().endswith(".pdf"):
		frappe.throw(_("Upload the report as a PDF file."))
	if cint(file_doc.file_size) > MAX_REPORT_MB * 1024 * 1024:
		frappe.throw(_("The file is larger than {0} MB.").format(MAX_REPORT_MB))
	try:
		parsed = report_parser.parse_pdf(file_doc.get_full_path())
	except Exception as e:
		frappe.throw(_("The PDF could not be read: {0}").format(str(e)))
	return file_doc, parsed


def _status_on_import(vendor_status):
	"""The tracker status a finding starts with, given the vendor's own status.

	Only a VAPT Manager (the SDL) closes findings, so an import leaves
	vendor-confirmed fixes in Moved to revalidation for the SDL to close."""
	if vendor_status == "Confirmed Fixed":
		return "Closed" if can_close_findings() else "Moved to revalidation"
	if vendor_status == "Fixed":
		return "Moved to revalidation"
	return "Open"


def _length_warnings(findings, limit=140):
	warnings = []
	for finding in findings:
		finding_id = str(finding.get("vendor_id") or finding.get("id") or "")
		if finding_id and not finding_id.startswith("#"):
			finding_id = "#" + finding_id
		for row, instance in enumerate(finding.get("instances") or [], 1):
			for field, label in (("url", "URL"), ("parameter", "parameter")):
				value = instance.get(field) or ""
				if not isinstance(value, str):
					value = str(value)
				if len(value) > limit:
					warnings.append(
						"Finding {0}, instance row {1}, {2}: {3} characters, limit {4} ({5})".format(
							finding_id, row, label, len(value), limit, value
						)
					)
	return warnings


@frappe.whitelist()
def preview_report(file_url):
	"""Read an uploaded report and show what would be imported. Saves nothing."""
	apps = _importable_applications()
	_file, parsed = _read_report(file_url)
	header = parsed["header"]
	def _key(x):
		return "".join(ch for ch in (x or "").lower() if ch.isalnum())

	wanted = _key(header.get("application"))
	matched = next((a.name for a in apps if wanted and _key(a.application_name) == wanted), None)

	duplicates = {"assessment": None, "findings": 0}
	if matched and header.get("report_date"):
		existing = frappe.db.get_value(
			"VAPT Assessment", {"application": matched, "report_date": header["report_date"]}, "name"
		)
		duplicates["assessment"] = existing
		if existing:
			ids = [f["vendor_id"] for f in parsed["findings"]]
			duplicates["findings"] = frappe.db.count(
				"VAPT Finding", {"assessment": existing, "vendor_finding_id": ["in", ids]}
			) if ids else 0
	return {
		"ok": parsed["ok"],
		"header": header,
		"assessment": parsed["assessment"],
		"warnings": list(parsed["warnings"]) + _length_warnings(parsed["findings"]),
		"findings": [
			{
				"vendor_id": f["vendor_id"], "title": f["title"], "severity": f["severity"],
				"finding_type": f["finding_type"], "cvss_score": f["cvss_score"],
				"instances": len(f["instances"]),
				"vendor_status": f.get("vendor_status", "Vulnerable"),
				"tracker_status": _status_on_import(f.get("vendor_status", "Vulnerable")),
			}
			for f in parsed["findings"]
		],
		"matchedApplication": matched,
		"applications": [{"id": a.name, "name": a.application_name} for a in apps],
		"vendorExists": bool(header.get("vendor") and frappe.db.exists("VAPT Assessment", {"vendor": header["vendor"]})),
		"duplicates": duplicates,
	}


@frappe.whitelist()
def import_report(file_url, application, finding_types=None):
	"""Create the vendor, assessment and findings from an uploaded report.

	Safe to repeat: an assessment for the same application and report date is
	reused, and findings already imported from it are skipped. Everything is
	saved together or not at all.
	"""
	allowed = {a.name for a in _importable_applications()}
	if application not in allowed:
		frappe.throw(_("You cannot import a report into {0}.").format(application), frappe.PermissionError)
	file_doc, parsed = _read_report(file_url)
	if not parsed["ok"] or not parsed["findings"]:
		frappe.throw(_("No findings were found in this file."))
	header, a = parsed["header"], parsed["assessment"]
	if not header.get("report_date"):
		frappe.throw(_("The report date could not be read from the file."))
	overrides = frappe.parse_json(finding_types) if finding_types else {}

	prior_import_flag = frappe.flags.in_import
	frappe.flags.in_import = True  # the finding controller skips workflow checks while importing
	try:
		vendor = header.get("vendor") or None  # plain text on the assessment

		assessment = frappe.db.get_value(
			"VAPT Assessment", {"application": application, "report_date": header["report_date"]}, "name"
		)
		if not assessment:
			doc = frappe.get_doc({
				"doctype": "VAPT Assessment",
				"application": application,
				"vendor": vendor,
				"assessment_type": a.get("assessment_type") or None,
				"status": "Report Received",
				"planned_start_date": a.get("start_date") or header["report_date"],
				"start_date": a.get("start_date") or None,
				"completion_date": a.get("completion_date") or None,
				"report_date": header["report_date"],
				"created_by_consultant": a.get("created_by_consultant"),
				"approved_by_consultant": a.get("approved_by_consultant"),
				"report": file_url,
				"remarks": _("Imported from the uploaded report on {0}.").format(nowdate()),
			})
			doc.insert(ignore_permissions=True)
			assessment = doc.name

		app_name = frappe.db.get_value("VAPT Application", application, "application_name")
		created = skipped = 0
		moved_on_import = False
		for f in parsed["findings"]:
			if frappe.db.exists("VAPT Finding", {"assessment": assessment, "vendor_finding_id": f["vendor_id"]}):
				skipped += 1
				continue
			ftype = overrides.get(f["vendor_id"]) or f["finding_type"]
			if ftype not in ("Application", "Server"):
				ftype = "Application"
			first = f["instances"][0]["url"] if f["instances"] else ""
			path = "/" + first.split("//", 1)[-1].split("/", 1)[1] if "//" in first and "/" in first.split("//", 1)[-1] else first
			vstatus = f.get("vendor_status") or "Vulnerable"
			if vstatus not in VENDOR_STATUSES:
				vstatus = "Vulnerable"
			status = _status_on_import(vstatus)
			doc = frappe.get_doc({
				"doctype": "VAPT Finding",
				"assessment": assessment,
				"vendor_finding_id": f["vendor_id"],
				"finding_type": ftype,
				"title": f["title"],
				"affected_item": path or app_name,
				"severity": f["severity"],
				"cvss_score": f["cvss_score"],
				"cvss_vector": f["cvss_vector"],
				"cause": f["cause"] or None,
				"impact": f["impact"] or None,
				"responsibility": f["responsibility"] or None,
				"difficulty": f["difficulty"] or None,
				"description": f["description"],
				"recommendation": f["recommendation"],
				"vendor_status": vstatus,
				# every new finding starts in the workflow's first state; see below
				"status": "Open",
				"date_identified": header["report_date"],
				# JSON fields are passed as text: a Python list would be read as child-table rows
				"instances": dump_json([
					{
						"url": i["url"], "parameter": i["parameter"],
						"instance_status": i.get("status") if i.get("status") in VENDOR_STATUSES else "Vulnerable",
					}
					for i in f["instances"]
				]),
				"finding_references": dump_json([{"reference_type": r["type"], "reference_id": r["id"], "description": r["description"]} for r in f["references"]]),
			})
			if vstatus != "Vulnerable":
				doc.log("Vendor status changed", None, status, _("Imported from the report. The vendor lists this finding as {0}.").format(vstatus))
			if status != "Open":
				doc.log("Status changed", "Open", status, _("Set by the report import from the vendor status {0}.").format(vstatus))
			doc.insert(ignore_permissions=True)
			if status != "Open":
				# The workflow only lets a new finding start as Open, so the starting
				# status the vendor implies is written straight to the saved finding.
				doc.status = status
				doc.closure_date = nowdate() if status == "Closed" else None
				doc.set_flags()
				doc.db_update()
				moved_on_import = True
			created += 1
		if moved_on_import:
			from timestamp.timestamp.doctype.vapt_assessment.vapt_assessment import update_assessment_counts

			update_assessment_counts(assessment)
	except Exception:
		frappe.db.rollback()
		raise
	finally:
		frappe.flags.in_import = prior_import_flag
	return {"assessment": assessment, "created": created, "skipped": skipped}


# --------------------------------------------------------------------------
# Reports: one row per assessment, and one report in full
# --------------------------------------------------------------------------
@frappe.whitelist()
def get_reports():
	"""Every assessment the user can see, with live finding counts."""
	rows = frappe.get_list(
		"VAPT Assessment",
		fields=[
			"name", "application", "vendor", "assessment_type", "status", "quarter_label",
			"start_date", "completion_date", "report_date", "report", "created_by_consultant", "approved_by_consultant",
		],
		order_by="report_date desc, creation desc",
		limit_page_length=0,
	)
	findings = frappe.get_list(
		"VAPT Finding", fields=["assessment", "severity", "status"], limit_page_length=0
	)
	counts = {}
	for f in findings:
		c = counts.setdefault(f.assessment, {"total": 0, "open": 0, "closed": 0, "critHigh": 0})
		c["total"] += 1
		if f.status == "Closed":
			c["closed"] += 1
		else:
			c["open"] += 1
			if f.severity in ("Critical", "High"):
				c["critHigh"] += 1
	if restricted_teams() is not None:
		# Team members only see reports that contain findings they are allowed to see
		rows = [r for r in rows if counts.get(r.name, {}).get("total")]
	names = {a: frappe.db.get_value("VAPT Application", a, "application_name") for a in {r.application for r in rows}}
	out = []
	for r in rows:
		c = counts.get(r.name, {"total": 0, "open": 0, "closed": 0, "critHigh": 0})
		out.append({
			"id": r.name, "application": names.get(r.application) or r.application, "vendor": r.vendor or "",
			"type": r.assessment_type or "", "status": r.status, "quarter": r.quarter_label or "",
			"start": str(r.start_date or ""), "end": str(r.completion_date or ""), "reportDate": str(r.report_date or ""),
			"reportFile": r.report or "", "createdBy": r.created_by_consultant or "", "approvedBy": r.approved_by_consultant or "",
			**c,
		})
	return out


@frappe.whitelist()
def get_report(name):
	"""One assessment with its findings in full, for the report view and printing."""
	frappe.has_permission("VAPT Assessment", "read", doc=name, throw=True)
	a = frappe.get_doc("VAPT Assessment", name)
	app = frappe.db.get_value(
		"VAPT Application", a.application,
		["application_name", "application_team", "cloud_owns_application_findings"], as_dict=True,
	)
	cloud = get_cloud_team()

	def _owners(r):
		return owner_names(
			a.application, r.responsible_team, app.application_team if app else None, cloud,
			cint(app.cloud_owns_application_findings) if app else 0,
		)

	rows = frappe.get_list(
		"VAPT Finding",
		filters={"assessment": name},
		fields=[
			"name", "vendor_finding_id", "title", "severity", "status", "finding_type", "cvss_score", "cvss_vector",
			"responsible_team", "target_date", "date_identified", "affected_item", "description", "recommendation",
			"cause", "impact", "difficulty", "responsibility", "instances", "finding_references",
		],
		limit_page_length=0,
	)
	if restricted_teams() is not None and not rows:
		frappe.throw(_("You do not have access to this report."), frappe.PermissionError)
	order = {s: i for i, s in enumerate(SEVERITIES)}
	rows.sort(key=lambda r: (order.get(r.severity, 9), r.vendor_finding_id or r.name))
	inst = {}
	refs = {}
	for r in rows:
		inst[r.name] = [
			{"url": i.get("url") or "", "parameter": i.get("parameter") or ""}
			for i in load_json(r.pop("instances", None)) if isinstance(i, dict)
		]
		refs[r.name] = [
			{"type": x.get("reference_type") or "", "id": x.get("reference_id") or "", "description": x.get("description") or ""}
			for x in load_json(r.pop("finding_references", None)) if isinstance(x, dict)
		]
	return {
		"id": a.name,
		"application": app.application_name if app else a.application,
		"team": app.application_team if app else "",
		"vendor": a.vendor or "", "type": a.assessment_type or "", "status": a.status, "quarter": a.quarter_label or "",
		"start": str(a.start_date or ""), "end": str(a.completion_date or ""), "reportDate": str(a.report_date or ""),
		"createdBy": a.created_by_consultant or "", "approvedBy": a.approved_by_consultant or "",
		"reportFile": a.report or "", "scope": a.scope_notes or "",
		"findings": [
			{
				"id": r.name, "vendorId": r.vendor_finding_id or "", "title": r.title, "severity": r.severity, "status": r.status,
				"type": r.finding_type, "cvss": r.cvss_score, "vector": r.cvss_vector or "", "team": r.responsible_team or "",
				"owners": _owners(r),
				"target": str(r.target_date or ""), "identified": str(r.date_identified or ""), "item": r.affected_item or "",
				"description": r.description or "", "recommendation": r.recommendation or "", "cause": r.cause or "",
				"impact": r.impact or "", "difficulty": r.difficulty or "", "responsibility": r.responsibility or "",
				"instances": inst.get(r.name, []), "references": refs.get(r.name, []),
			}
			for r in rows
		],
	}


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
