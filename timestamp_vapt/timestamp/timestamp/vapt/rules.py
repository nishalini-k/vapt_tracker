"""Pure business rules for the VAPT Tracker.

Nothing here imports Frappe, so every rule can be unit-tested with plain
``python -m unittest`` and reused from the DocType controllers, the reports,
the scheduled jobs and the tracker page without drifting apart.
"""

from datetime import date, timedelta

# ---------------------------------------------------------------------------
# Vocabulary (taken from the Security Brigade report format)
# ---------------------------------------------------------------------------
APPLICATION = "Application"
SERVER = "Server"
FINDING_TYPES = (APPLICATION, SERVER)

SEVERITIES = ("Critical", "High", "Medium", "Low", "Informational")

# Internal remediation workflow
STATUSES = (
	"Open",
	"Moved to revalidation",
	"Reopened",
	"Closed",
)
DONE_STATUSES = ("Closed",)
# Statuses only a coordinator may set
COORDINATOR_ONLY_STATUSES = ("Reopened",)
# Statuses only a coordinator or a VAPT Manager (the application's SDL) may set
CLOSE_STATUSES = ("Closed",)
# The only status moves allowed (used when the Frappe Workflow is switched off)
ALLOWED_MOVES = (
	("Open", "Moved to revalidation"),
	("Moved to revalidation", "Closed"),
	("Moved to revalidation", "Reopened"),
	("Reopened", "Closed"),
)

# The vendor's own view of a finding, kept separate from our workflow
VENDOR_STATUSES = ("Vulnerable", "Accepted Risk", "Fixed", "Confirmed Fixed")

# Why a team cannot close a finding (written justification)
JUSTIFICATION_CATEGORIES = (
	"Third-party or vendor dependency",
	"Business or operational constraint",
	"Compensating control in place",
	"Not exploitable in our environment",
	"Waiting for a scheduled release",
	"Other",
)
JUSTIFICATION_MIN_CHARS = 15


def check_justification(category, text):
	"""Return a message describing what is wrong, or None when it is acceptable."""
	if category not in JUSTIFICATION_CATEGORIES:
		return "Choose a reason category."
	if len((text or "").strip()) < JUSTIFICATION_MIN_CHARS:
		return "Explain the reason in at least %d characters." % JUSTIFICATION_MIN_CHARS
	return None


# Environment rollout state
ENV_STATES = ("Pending", "Fixed", "N/A")

ASSESSMENT_STATUSES = (
	"Planned",
	"Assessment In Progress",
	"Report Received",
	"Remediation In Progress",
	"Retest Pending",
	"Completed",
)

# Vendor taxonomy seen in the report
CAUSES = (
	"Insufficient Authorization",
	"Insufficient Patch Management",
	"Insufficient Encryption",
	"Insufficient Input Validation",
	"Insecure Configuration",
	"Insufficient Transport Layer Protection",
	"Insecure Coding",
	"Design and Logic Flaw",
	"Application Misconfiguration",
	"Brute Force Susceptibility",
	"Other",
)
IMPACTS = (
	"Integrity Compromise",
	"Information Disclosure",
	"User Account Compromise",
	"Application Process Bypass",
	"Application Compromise",
	"Encryption Compromise",
	"Denial Of Service",
	"Access Compromised",
	"Database Compromise",
	"Other",
)
RESPONSIBILITIES = ("Developer", "Network Administrator", "Database Administrator", "System Administrator", "Other")
DIFFICULTIES = ("Easy", "Medium", "Difficult")

DEFAULT_TARGET_DAYS = {
	"Critical": 15,
	"High": 30,
	"Medium": 60,
	"Low": 90,
	"Informational": 180,
}


# ---------------------------------------------------------------------------
# Ownership: the one rule everything depends on
# ---------------------------------------------------------------------------
def determine_responsible_team(
	finding_type, cloud_owns_application_findings, application_team, cloud_team
):
	"""Return the team that owns a finding.

	| Finding type | Cloud-owned application? | Owner                |
	|--------------|--------------------------|----------------------|
	| Server       | any                      | Cloud Team           |
	| Application  | yes (e.g. Temenos LMS)   | Cloud Team           |
	| Application  | no                       | the application team |
	"""
	if finding_type == SERVER:
		return cloud_team
	if finding_type == APPLICATION:
		return cloud_team if cloud_owns_application_findings else application_team
	raise ValueError(f"Unknown finding type: {finding_type!r}")


def explain_ownership(
	finding_type, application_name, cloud_owns_application_findings, application_team, cloud_team
):
	"""Plain-language reason for the ownership decision, shown on the form."""
	if finding_type == SERVER:
		return f"Server-level findings are owned by the {cloud_team} for every application."
	if cloud_owns_application_findings:
		return (
			f"{application_name} is a special case: the {cloud_team} owns both "
			"application-level and server-level findings."
		)
	return f"Application-level findings for {application_name} are owned by {application_team}."


# ---------------------------------------------------------------------------
# CVSS
# ---------------------------------------------------------------------------
def severity_from_cvss(score):
	"""Map a CVSS v3 base score to a severity band (None when not applicable)."""
	if score is None:
		return None
	score = float(score)
	if score >= 9.0:
		return "Critical"
	if score >= 7.0:
		return "High"
	if score >= 4.0:
		return "Medium"
	if score > 0:
		return "Low"
	return "Informational"


def parse_cvss_vector(vector):
	"""Split a CVSS:3.x vector string into its metrics.

	``"CVSS:3.1/AV:A/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N"`` becomes
	``{"version": "3.1", "AV": "A", "AC": "L", ...}``. Returns None if the
	string does not look like a CVSS vector, so a typo never blocks a save.
	"""
	if not vector:
		return None
	parts = [p for p in str(vector).strip().split("/") if p]
	if not parts or not parts[0].upper().startswith("CVSS:"):
		return None
	out = {"version": parts[0].split(":", 1)[1]}
	for part in parts[1:]:
		if ":" in part:
			key, value = part.split(":", 1)
			out[key.upper()] = value.upper()
	return out


# ---------------------------------------------------------------------------
# Status, environments and flags
# ---------------------------------------------------------------------------
def is_open(status):
	return status not in DONE_STATUSES


def can_close(prod_state):
	"""A finding may only be closed once production is fixed or not applicable."""
	return prod_state in ("Fixed", "N/A")


def compute_flags(status, severity, target_date, today, escalation_days=7):
	"""Overdue / days-remaining / escalation flags for a finding.

	``days_remaining`` is negative when overdue and 0 once the finding is done.
	A finding needs escalation when it is Critical or High and is either overdue
	by ``escalation_days`` or more, or has been reopened.
	"""
	opened = is_open(status)
	days = (target_date - today).days if (opened and target_date) else 0
	overdue = bool(opened and target_date and target_date < today)
	escalate = bool(
		severity in ("Critical", "High")
		and (
			(overdue and (today - target_date).days >= escalation_days)
			or status == "Reopened"
		)
	)
	return {"is_overdue": int(overdue), "days_remaining": days, "needs_escalation": int(escalate)}


def completion_percent(done, total):
	return round(100 * done / total) if total else 0


# ---------------------------------------------------------------------------
# Quarters (financial-year aware)
# ---------------------------------------------------------------------------
def quarter_info(on_date, fy_start_month=4):
	"""Return quarter details for ``on_date``.

	``fy_start_month`` is the first month of the financial year (4 = April for
	India, 1 = calendar year). For 2026-11-27 with an April start this gives
	``{"quarter": "Q3", "financial_year": "FY 2026-27", "label": "Q3 FY26-27", ...}``.
	"""
	month, year = on_date.month, on_date.year
	fy_start_year = year if month >= fy_start_month else year - 1
	q_index = ((month - fy_start_month) % 12) // 3  # 0..3

	start_abs = (fy_start_month - 1) + 3 * q_index
	start = date(fy_start_year + start_abs // 12, start_abs % 12 + 1, 1)
	end_abs = start_abs + 3
	end = date(fy_start_year + end_abs // 12, end_abs % 12 + 1, 1) - timedelta(days=1)

	if fy_start_month == 1:
		financial_year = f"FY {fy_start_year}"
		short = f"FY{fy_start_year % 100:02d}"
	else:
		financial_year = f"FY {fy_start_year}-{(fy_start_year + 1) % 100:02d}"
		short = f"FY{fy_start_year % 100:02d}-{(fy_start_year + 1) % 100:02d}"

	quarter = f"Q{q_index + 1}"
	return {
		"quarter": quarter,
		"financial_year": financial_year,
		"label": f"{quarter} {short}",
		"order": fy_start_year * 10 + q_index + 1,
		"start": start,
		"end": end,
	}
