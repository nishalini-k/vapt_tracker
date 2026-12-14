"""The VAPT Finding status flow, kept as a Frappe Workflow.

The states, the moves between them, who may make each move and the
conditions (evidence attached, Prod fixed) live in the Workflow record
"VAPT Finding Status" (Desk: /app/workflow). Frappe enforces it on every
save, from the Desk form and from the tracker page alike.

Create it once (safe to repeat; an existing workflow is left as it is):
    bench --site site1.local execute timestamp.timestamp.vapt.workflow.run
Rebuild it from this file, replacing edits made in Desk:
    bench --site site1.local execute timestamp.timestamp.vapt.workflow.run --kwargs "{'reset': 1}"
"""

import frappe
from frappe import _
from frappe.utils import cint

from timestamp.timestamp.vapt.utils import COORDINATOR_ROLE, ENGINEER_ROLE

WORKFLOW_NAME = "VAPT Finding Status"
DOCTYPE = "VAPT Finding"
STATE_FIELD = "status"

TEAM = (ENGINEER_ROLE, COORDINATOR_ROLE, "System Manager")  # engineer of the owning team, or coordinator
COORD = (COORDINATOR_ROLE, "System Manager")

# state -> (indicator style, roles that may edit the finding while it is in this state)
STATES = (
	("Open", "Warning", TEAM),
	("Addressed", "Info", TEAM),
	("Moved to revalidation", "Primary", TEAM),
	("Reconfirmation", "Primary", TEAM),
	("Reopened", "Danger", TEAM),
	("Closed", "Success", COORD),
)

EVIDENCE = (
	'frappe.db.get_value("File", {"attached_to_doctype": "VAPT Finding", '
	'"attached_to_name": doc.name}, "name")'
)
PROD_DONE = 'doc.prod_state in ("Fixed", "N/A")'

# (from, action, to, roles, condition)
TRANSITIONS = (
	("Open", "Mark Addressed", "Addressed", TEAM, None),
	("Open", "Send for Revalidation", "Moved to revalidation", TEAM, EVIDENCE),
	("Addressed", "Back to Open", "Open", TEAM, None),
	("Addressed", "Send for Revalidation", "Moved to revalidation", TEAM, EVIDENCE),
	("Moved to revalidation", "Back to Addressed", "Addressed", TEAM, None),
	("Moved to revalidation", "Reconfirm", "Reconfirmation", COORD, None),
	("Moved to revalidation", "Reopen", "Reopened", COORD, None),
	("Reconfirmation", "Close", "Closed", COORD, PROD_DONE),
	("Reconfirmation", "Reopen", "Reopened", COORD, None),
	("Reopened", "Mark Addressed", "Addressed", TEAM, None),
	("Reopened", "Send for Revalidation", "Moved to revalidation", TEAM, EVIDENCE),
	("Closed", "Reopen", "Reopened", COORD, None),
)

# Plain-language reasons shown when a move exists but its condition is not met
CONDITION_MESSAGES = {
	EVIDENCE: "Attach evidence of the fix to the finding first.",
	PROD_DONE: "Set Prod to Fixed or N/A first.",
}


# --------------------------------------------------------------------------
# Setup
# --------------------------------------------------------------------------
def run(reset=0):
	"""Create the workflow states, actions and the workflow itself."""
	made_states, made_actions = [], []
	for state, style, _roles in STATES:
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
		for state, _style, roles in STATES:
			for role in roles:
				wf.append("states", {"state": state, "doc_status": "0", "allow_edit": role})
		for src, action, dst, roles, condition in TRANSITIONS:
			for role in roles:
				wf.append(
					"transitions",
					{
						"state": src,
						"action": action,
						"next_state": dst,
						"allowed": role,
						"allow_self_approval": 1,
						"condition": condition,
					},
				)
		if exists:
			wf.save(ignore_permissions=True)
		else:
			wf.insert(ignore_permissions=True)
		result = "rebuilt" if exists else "created"

	frappe.db.commit()
	frappe.clear_cache(doctype=DOCTYPE)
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


def moves_for(doc, user=None):
	"""Every move the user's roles allow from the finding's current status.

	Returns [{"status", "action", "blocked"}]; blocked is None when the move can
	be made now, otherwise the reason it cannot (its condition is not met)."""
	workflow = active_workflow()
	if not workflow:
		return None
	roles = set(frappe.get_roles(user or frappe.session.user))
	moves = {}
	for t in workflow.transitions:
		if t.state != doc.get(STATE_FIELD) or t.allowed not in roles:
			continue
		ok = _condition_met(t, doc)
		current = moves.get(t.next_state)
		if current and current["blocked"] is None:
			continue
		moves[t.next_state] = {
			"status": t.next_state,
			"action": t.action,
			"blocked": None if ok else _(CONDITION_MESSAGES.get(t.condition, "The workflow condition for this move is not met.")),
		}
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
