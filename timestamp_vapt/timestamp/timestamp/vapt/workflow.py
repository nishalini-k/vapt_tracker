"""The VAPT Finding status flow, kept as a Frappe Workflow.

The states, the moves between them, who may make each move and the
condition (Prod Fixed or N/A to close) live in the Workflow record
"VAPT Finding Status" (Desk: /app/workflow). Frappe enforces it on every
save, from the Desk form and from the tracker page alike.

Create it once (safe to repeat; an existing workflow is left as it is):
    bench --site site1.local execute timestamp.timestamp.vapt.workflow.run
Rebuild it from this file (one row per status and per move), replacing edits made in Desk:
    bench --site site1.local execute timestamp.timestamp.vapt.workflow.run --kwargs "{'reset': 1}"
"""

import frappe
from frappe import _
from frappe.utils import cint

from timestamp.timestamp.vapt.utils import COORDINATOR_ROLE, ENGINEER_ROLE, MANAGER_ROLE

WORKFLOW_NAME = "VAPT Finding Status"
DOCTYPE = "VAPT Finding"
STATE_FIELD = "status"

# Frappe takes one role per row. So that every status and every move is a
# single row, each row is open to "All" (every user has it) and who may make
# the move is checked in the row's condition, with one check for several roles.
ALLOWED_ROLE = "All"
# Which findings a user may change at all (engineer: own team; VAPT Manager, the
# SDL: own applications; coordinator: all) is the row-level write permission in
# vapt_finding.has_permission, which Frappe checks before any of these moves.
TEAM = (ENGINEER_ROLE, MANAGER_ROLE, COORDINATOR_ROLE, "System Manager")
COORD = (COORDINATOR_ROLE, "System Manager")
CLOSERS = (MANAGER_ROLE, COORDINATOR_ROLE, "System Manager")  # SDL of the application, or coordinator


def has_any_role(roles):
	"""A workflow condition: true when the current user has any of these roles."""
	names = ", ".join(f'"{r}"' for r in roles)
	return (
		'frappe.db.get_value("Has Role", {"parent": frappe.session.user, "parenttype": "User", '
		f'"role": ["in", [{names}]]}}, "name")'
	)


TEAM_CAN = has_any_role(TEAM)
COORD_CAN = has_any_role(COORD)
CLOSE_CAN = has_any_role(CLOSERS)
ACCESS_CHECKS = (TEAM_CAN, COORD_CAN, CLOSE_CAN)

# state -> (indicator style, role that may edit the finding in the Desk form while in this state)
STATES = (
	("Open", "Warning", ALLOWED_ROLE),
	("Moved to revalidation", "Primary", ALLOWED_ROLE),
	("Reopened", "Danger", ALLOWED_ROLE),
	("Closed", "Success", COORDINATOR_ROLE),
)

PROD_DONE = 'doc.prod_state in ("Fixed", "N/A")'

# (from, action, to, who, extra requirement). The only moves allowed:
#   Open -> Moved to revalidation -> Closed
#   Open -> Moved to revalidation -> Reopened -> Closed
# Closing: the application's SDL (VAPT Manager) or the coordinator. Reopening: the coordinator.
TRANSITIONS = (
	("Open", "Send for Revalidation", "Moved to revalidation", TEAM_CAN, None),
	("Moved to revalidation", "Close", "Closed", CLOSE_CAN, PROD_DONE),
	("Moved to revalidation", "Reopen", "Reopened", COORD_CAN, None),
	("Reopened", "Close", "Closed", CLOSE_CAN, PROD_DONE),
)

# Statuses taken out of the flow, and where findings still in them are moved
RETIRED_STATUSES = {"Addressed": "Open", "Reconfirmation": "Moved to revalidation"}


def condition_for(who, extra):
	return f"{who} and ({extra})" if extra else who


# Plain-language reasons shown when a move is allowed for the user but its requirement is not met
CONDITION_MESSAGES = {
	PROD_DONE: "Set Prod to Fixed or N/A first.",
}


# --------------------------------------------------------------------------
# Setup
# --------------------------------------------------------------------------
def move_retired_statuses():
	"""Move findings still in a retired status (Addressed, Reconfirmation).

	Only the status changes (plus one history row per finding); nothing is
	deleted and the finding's modified time is kept. Safe to repeat."""
	from frappe.utils import now_datetime

	from timestamp.timestamp.vapt.utils import dump_json, load_json

	moved = {}
	for old, new in RETIRED_STATUSES.items():
		names = frappe.get_all(DOCTYPE, filters={STATE_FIELD: old}, pluck="name")
		for name in names:
			history = load_json(frappe.db.get_value(DOCTYPE, name, "status_log"))
			history.append(
				{
					"logged_on": str(now_datetime()),
					"user": frappe.session.user,
					"event": "Status changed",
					"from_value": old,
					"to_value": new,
					"remarks": f"{old} was removed from the status flow.",
				}
			)
			frappe.db.set_value(
				DOCTYPE, name, {STATE_FIELD: new, "status_log": dump_json(history)}, update_modified=False
			)
		moved[old] = len(names)
	return moved


def run(reset=0):
	"""Move findings off retired statuses, refresh the VAPT Finding status
	options, then create (or with reset=1 rebuild) the workflow."""
	moved = move_retired_statuses()
	# pick up the status options from vapt_finding.json without a full migrate
	frappe.reload_doc("timestamp", "doctype", "vapt_finding", force=True)

	made_states, made_actions = [], []
	for state, style, _role in STATES:
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(
				ignore_permissions=True
			)
			made_states.append(state)
	for action in sorted({t[1] for t in TRANSITIONS}):
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True
			)
			made_actions.append(action)

	exists = frappe.db.exists("Workflow", WORKFLOW_NAME)
	if exists and not cint(reset):
		result = "already there (left as it is; pass reset=1 to rebuild it)"
	else:
		wf = frappe.get_doc("Workflow", WORKFLOW_NAME) if exists else frappe.new_doc("Workflow")
		wf.workflow_name = WORKFLOW_NAME
		wf.document_type = DOCTYPE
		wf.workflow_state_field = STATE_FIELD
		wf.is_active = 1
		wf.override_status = 0
		wf.send_email_alert = 0
		wf.set("states", [])
		wf.set("transitions", [])
		for state, _style, role in STATES:
			# optional: Frappe makes no Workflow Action to-dos for it (emails are off too)
			wf.append("states", {"state": state, "doc_status": "0", "allow_edit": role, "is_optional_state": 1})
		for src, action, dst, who, extra in TRANSITIONS:
			wf.append(
				"transitions",
				{
					"state": src,
					"action": action,
					"next_state": dst,
					"allowed": ALLOWED_ROLE,
					"allow_self_approval": 1,
					"condition": condition_for(who, extra),
				},
			)
		if exists:
			wf.save(ignore_permissions=True)
		else:
			wf.insert(ignore_permissions=True)
		result = "rebuilt" if exists else "created"

	frappe.db.commit()
	frappe.clear_cache(doctype=DOCTYPE)
	for old, count in moved.items():
		print(f"Findings moved from {old} to {RETIRED_STATUSES[old]}: {count}")
	print("Workflow states created:", ", ".join(made_states) or "none")
	print("Workflow actions created:", ", ".join(made_actions) or "none")
	print(f"Workflow '{WORKFLOW_NAME}':", result)


# --------------------------------------------------------------------------
# Reading the workflow
# --------------------------------------------------------------------------
def active_workflow():
	"""The active Workflow document for VAPT Finding, or None."""
	from frappe.model.workflow import get_workflow, get_workflow_name

	return get_workflow(DOCTYPE) if get_workflow_name(DOCTYPE) else None


def _condition_met(transition, doc):
	from frappe.model.workflow import is_transition_condition_satisfied

	return is_transition_condition_satisfied(transition, doc)


def _split_condition(condition):
	"""Split "<who> and (<requirement>)" into its two parts.

	A condition written another way in Desk is treated as all requirement."""
	condition = (condition or "").strip()
	for who in ACCESS_CHECKS:
		if condition == who:
			return who, None
		prefix = who + " and ("
		if condition.startswith(prefix) and condition.endswith(")"):
			return who, condition[len(prefix) : -1]
	return None, condition or None


def moves_for(doc, user=None):
	"""Every move the current user may make from the finding's current status.

	Returns [{"status", "action", "blocked"}]. A move whose access check fails is
	left out; blocked is the reason when the user has access but the move's
	requirement (Prod fixed to close) is not met yet, otherwise None."""
	workflow = active_workflow()
	if not workflow:
		return None
	roles = set(frappe.get_roles(user or frappe.session.user))
	moves = {}
	for t in workflow.transitions:
		if t.state != doc.get(STATE_FIELD) or t.allowed not in roles:
			continue
		if _condition_met(t, doc):
			blocked = None
		else:
			who, extra = _split_condition(t.condition)
			if who and not _condition_met(frappe._dict(condition=who), doc):
				continue  # this user has no access to the move
			blocked = _(CONDITION_MESSAGES.get(extra, "The workflow condition for this move is not met."))
		current = moves.get(t.next_state)
		if current and current["blocked"] is None:
			continue
		moves[t.next_state] = {"status": t.next_state, "action": t.action, "blocked": blocked}
	return list(moves.values())


def blocked_reason(before, new_status, user=None):
	"""Why the user cannot move `before` (the saved finding) to new_status, or None."""
	moves = moves_for(before, user)
	if moves is None:
		return None
	move = next((m for m in moves if m["status"] == new_status), None)
	if not move:
		return _("Your role cannot move a finding from {0} to {1}. The allowed moves are set in the workflow {2}.").format(
			_(before.get(STATE_FIELD)), _(new_status), WORKFLOW_NAME
		)
	return move["blocked"]
