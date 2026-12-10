"""SQL behind the dashboards, reports and e-mail digests.

Every query takes an optional quarter label such as ``"Q3 FY26-27"`` and
respects team restrictions: engineers only see numbers for their own teams.
"""

import frappe
from frappe.utils import cint, nowdate

from timestamp.timestamp.vapt.rules import completion_percent
from timestamp.timestamp.vapt.utils import (
	parse_lines,
	current_quarter_info,
	get_cloud_team,
	get_escalation_days,
	restricted_teams,
)

OPEN_SQL = "status != 'Closed'"


def _team_clause(alias, params):
	"""SQL fragment restricting findings to the signed-in user's teams."""
	teams = restricted_teams()
	if teams is None:
		return ""
	if not teams:
		return " and 1 = 0"
	params["_teams"] = tuple(teams)
	return f" and {alias}.responsible_team in %(_teams)s"


# --------------------------------------------------------------------------
def get_quarters():
	rows = frappe.db.sql(
		"""select quarter_label, max(quarter_order) as o from `tabVAPT Assessment`
		where quarter_label is not null and quarter_label != ''
		group by quarter_label order by o desc""",
		as_dict=True,
	)
	labels = [r.quarter_label for r in rows]
	current = current_quarter_info()["label"]
	if current not in labels:
		labels.insert(0, current)
	return {"quarters": labels, "current": current}


# --------------------------------------------------------------------------
def kpis(quarter=None):
	params = {"today": nowdate()}
	qf = ""
	if quarter and quarter != "All":
		qf = " and assessment_quarter = %(quarter)s"
		params["quarter"] = quarter
	team_sql = _team_clause("`tabVAPT Finding`", params)

	f = frappe.db.sql(
		f"""
		select count(*) as total,
			coalesce(sum(finding_type = 'Application'), 0) as application_level,
			coalesce(sum(finding_type = 'Server'), 0) as server_level,
			coalesce(sum(status = 'Closed'), 0) as closed,
			coalesce(sum({OPEN_SQL}), 0) as open_findings,
			coalesce(sum(severity in ('Critical', 'High')), 0) as critical_high,
			coalesce(sum(severity = 'Critical'), 0) as critical,
			coalesce(sum({OPEN_SQL} and target_date < %(today)s), 0) as overdue,
			coalesce(sum(status = 'Reopened'), 0) as reopened,
			coalesce(sum(needs_escalation = 1), 0) as escalations
		from `tabVAPT Finding` where 1 = 1 {qf} {team_sql}
		""",
		params,
		as_dict=True,
	)[0]

	aq = ""
	if quarter and quarter != "All":
		aq = " where quarter_label = %(quarter)s"
	a = frappe.db.sql(
		f"""select count(*) as total, count(distinct application) as apps,
			coalesce(sum(status = 'Completed'), 0) as completed,
			coalesce(sum(is_delayed = 1), 0) as delayed
		from `tabVAPT Assessment` {aq}""",
		params,
		as_dict=True,
	)[0]

	out = {k: cint(v) for k, v in f.items()}
	out.update(
		applications_in_scope=cint(a.apps),
		assessments_total=cint(a.total),
		assessments_completed=cint(a.completed),
		delayed_assessments=cint(a.delayed),
		completion_pct=completion_percent(out["closed"], out["total"]),
	)
	return out


# --------------------------------------------------------------------------
def by_status(quarter=None):
	params = {}
	qf = ""
	if quarter and quarter != "All":
		qf = " and f.assessment_quarter = %(quarter)s"
		params["quarter"] = quarter
	team_sql = _team_clause("f", params)
	rows = frappe.db.sql(
		f"""select f.status, count(*) as n from `tabVAPT Finding` f
		where 1 = 1 {qf} {team_sql} group by f.status""",
		params,
		as_dict=True,
	)
	return {r.status: cint(r.n) for r in rows}


def by_severity(quarter=None):
	params = {"today": nowdate()}
	qf = ""
	if quarter and quarter != "All":
		qf = " and f.assessment_quarter = %(quarter)s"
		params["quarter"] = quarter
	team_sql = _team_clause("f", params)
	rows = frappe.db.sql(
		f"""select f.severity,
			count(*) as total,
			coalesce(sum(f.status = 'Closed'), 0) as closed,
			coalesce(sum(f.status != 'Closed' and f.target_date >= %(today)s), 0) as open_ontime,
			coalesce(sum(f.status != 'Closed' and f.target_date < %(today)s), 0) as overdue
		from `tabVAPT Finding` f where 1 = 1 {qf} {team_sql} group by f.severity""",
		params,
		as_dict=True,
	)
	return [{k: (v if k == "severity" else cint(v)) for k, v in r.items()} for r in rows]


# --------------------------------------------------------------------------
def team_summary(quarter=None):
	params = {"cloud": get_cloud_team(), "today": nowdate()}
	on_extra = ""
	if quarter and quarter != "All":
		on_extra = " and f.assessment_quarter = %(quarter)s"
		params["quarter"] = quarter

	where = "1 = 1"
	teams = restricted_teams()
	if teams is not None:
		if not teams:
			return []
		where += " and t.name in %(_teams)s"
		params["_teams"] = tuple(teams)

	rows = frappe.db.sql(
		f"""
		select t.name as team,
			count(f.name) as total,
			coalesce(sum(f.finding_type = 'Application'), 0) as application_level,
			coalesce(sum(f.finding_type = 'Server'), 0) as server_level,
			coalesce(sum(a.cloud_owns_application_findings = 1), 0) as cloud_owned_app_findings,
			coalesce(sum(f.status != 'Closed'), 0) as open_findings,
			coalesce(sum(f.status = 'Closed'), 0) as closed_findings,
			coalesce(sum(f.severity in ('Critical', 'High')), 0) as critical_high,
			coalesce(sum(f.status != 'Closed' and f.target_date < %(today)s), 0) as overdue
		from `tabUser Group` t
		left join `tabVAPT Finding` f on f.responsible_team = t.name {on_extra}
		left join `tabVAPT Application` a on a.name = f.application
		where {where}
		group by t.name
		order by (t.name = %(cloud)s) desc, t.name
		""",
		params,
		as_dict=True,
	)
	for r in rows:
		for k in list(r):
			if k != "team":
				r[k] = cint(r[k])
		r["completion_pct"] = completion_percent(r["closed_findings"], r["total"])
	return rows


# --------------------------------------------------------------------------
def application_summary(quarter=None):
	quarter = quarter or current_quarter_info()["label"]
	params = {"quarter": quarter, "today": nowdate()}
	team_sql = _team_clause("f", params)
	rows = frappe.db.sql(
		f"""
		select a.name as application, a.application_id, a.application_owner,
			a.application_team, a.cloud_owns_application_findings as cloud_owns,
			a.last_assessment_date, a.next_assessment_date,
			a.servers as servers_text,
			s.name as assessment, s.status as assessment_status, s.is_delayed,
			count(f.name) as total,
			coalesce(sum(f.status != 'Closed'), 0) as open_findings,
			coalesce(sum(f.status = 'Closed'), 0) as closed_findings,
			coalesce(sum(f.severity = 'Critical'), 0) as critical,
			coalesce(sum(f.severity in ('Critical','High')), 0) as critical_high,
			coalesce(sum(f.status != 'Closed' and f.target_date < %(today)s), 0) as overdue
		from `tabVAPT Application` a
		left join `tabVAPT Assessment` s on s.application = a.name and s.quarter_label = %(quarter)s
		left join `tabVAPT Finding` f on f.assessment = s.name {team_sql}
		where a.in_scope = 1
		group by a.name, s.name
		order by a.name
		""",
		params,
		as_dict=True,
	)
	cloud = get_cloud_team()
	for r in rows:
		r["servers"] = len(parse_lines(r.pop("servers_text", None)))
		for k in ("servers", "total", "open_findings", "closed_findings", "critical",
				  "critical_high", "overdue"):
			r[k] = cint(r[k])
		r["assessment_status"] = r.assessment_status or "Not planned"
		r["completion_pct"] = completion_percent(r["closed_findings"], r["total"])
		if cint(r["cloud_owns"]):
			r["responsible_teams"] = f"{cloud} (application and server)"
		else:
			r["responsible_teams"] = f"{cloud} (server) / {r.application_team} (application)"
	return rows


# --------------------------------------------------------------------------
_ATTENTION_FIELDS = """
	f.name, f.title, f.application, f.severity, f.status, f.responsible_team,
	f.assigned_engineer, f.target_date, f.cvss_score, f.uat_state, f.prod_state,
	greatest(datediff(%(today)s, f.target_date), 0) as days_overdue
"""
_SEV_ORDER = "field(f.severity, 'Critical', 'High', 'Medium', 'Low', 'Informational')"


def attention(quarter=None, limit=50):
	params = {"today": nowdate(), "esc": get_escalation_days(), "limit": limit}
	qf = ""
	if quarter and quarter != "All":
		qf = " and f.assessment_quarter = %(quarter)s"
		params["quarter"] = quarter
	team_sql = _team_clause("f", params)
	base = f"from `tabVAPT Finding` f where 1 = 1 {qf} {team_sql}"

	def fetch(condition):
		return frappe.db.sql(
			f"""select {_ATTENTION_FIELDS} {base} and {condition}
			order by {_SEV_ORDER}, f.target_date limit %(limit)s""",
			params,
			as_dict=True,
		)

	open_f = "f.status != 'Closed'"
	out = {
		"critical_high_open": fetch(f"{open_f} and f.severity in ('Critical', 'High')"),
		"overdue": fetch(f"{open_f} and f.target_date < %(today)s"),
		"reopened": fetch("f.status = 'Reopened'"),
		"escalations": fetch(
			f"f.severity in ('Critical', 'High') and (f.status = 'Reopened' or "
			f"({open_f} and datediff(%(today)s, f.target_date) >= %(esc)s))"
		),
	}

	dq = ""
	if quarter and quarter != "All":
		dq = " and quarter_label = %(quarter)s"
	out["delayed_assessments"] = frappe.db.sql(
		f"""select name, application, vendor, planned_start_date, quarter_label
		from `tabVAPT Assessment`
		where status = 'Planned' and planned_start_date < %(today)s {dq}
		order by planned_start_date""",
		params,
		as_dict=True,
	)
	return out


# --------------------------------------------------------------------------
def trend(last_n=4):
	quarters = frappe.db.sql(
		"""select quarter_label, max(quarter_order) as o, min(quarter_start) as s, max(quarter_end) as e
		from `tabVAPT Assessment` where quarter_label is not null and quarter_label != ''
		group by quarter_label order by o desc limit %s""",
		last_n,
		as_dict=True,
	)
	out = []
	for q in reversed(quarters):
		params = {"label": q.quarter_label, "s": q.s, "e": q.e}
		team_sql = _team_clause("f", params)
		identified = frappe.db.sql(
			f"select count(*) from `tabVAPT Finding` f where f.assessment_quarter = %(label)s {team_sql}",
			params,
		)[0][0]
		closed = frappe.db.sql(
			f"""select count(*) from `tabVAPT Finding` f
			where f.closure_date between %(s)s and %(e)s {team_sql}""",
			params,
		)[0][0]
		out.append(
			{"quarter": q.quarter_label, "identified": cint(identified), "closed": cint(closed)}
		)
	return out


# --------------------------------------------------------------------------
def findings_list(quarter=None, application=None, severity=None, status=None, search=None, limit=500):
	"""Rows for the tracker's findings table."""
	params = {"today": nowdate(), "limit": cint(limit)}
	where = ["1 = 1"]
	if quarter and quarter != "All":
		where.append("f.assessment_quarter = %(quarter)s")
		params["quarter"] = quarter
	if application and application != "All":
		where.append("f.application = %(application)s")
		params["application"] = application
	if severity and severity != "All":
		where.append("f.severity = %(severity)s")
		params["severity"] = severity
	if status and status != "All":
		where.append("f.status = %(status)s")
		params["status"] = status
	if search:
		where.append("(f.name like %(search)s or f.title like %(search)s or f.affected_item like %(search)s)")
		params["search"] = f"%{search}%"
	team_sql = _team_clause("f", params)

	return frappe.db.sql(
		f"""
		select f.name, f.title, f.application, f.assessment_quarter, f.finding_type,
			f.affected_item, f.severity, f.cvss_score, f.responsible_team, f.owner_overridden,
			f.assigned_engineer, f.status, f.vendor_status, f.uat_state, f.uat_fixed_on,
			f.prod_state, f.prod_fixed_on, f.date_identified, f.target_date, f.closure_date,
			f.is_overdue, f.days_remaining, f.needs_escalation,
			greatest(datediff(%(today)s, f.target_date), 0) as days_overdue
		from `tabVAPT Finding` f
		where {" and ".join(where)} {team_sql}
		order by {_SEV_ORDER}, f.target_date
		limit %(limit)s
		""",
		params,
		as_dict=True,
	)
