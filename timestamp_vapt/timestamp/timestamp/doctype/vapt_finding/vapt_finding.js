// Copyright (c) 2026, Sentinel and contributors
// For license information, please see license.txt

const VAPT_STATUS_COLOR = {
	"Open": "gray",
	"Addressed": "blue",
	"Moved to revalidation": "purple",
	"Reconfirmation": "orange",
	"Reopened": "red",
	"Closed": "green",
};

frappe.ui.form.on("VAPT Finding", {
	setup(frm) {
		// Only members of the responsible team (a User Group) can be assigned
		frm.set_query("assigned_engineer", () => ({
			query: "timestamp.timestamp.vapt.api.team_member_query",
			filters: { team: frm.doc.responsible_team },
		}));
	},
	refresh(frm) {
		frm.add_custom_button(__("Open VAPT Dashboard"), () => frappe.set_route("vapt-dashboard", "findings"));
		if (frm.is_new()) return;

		frm.page.set_indicator(__(frm.doc.status), VAPT_STATUS_COLOR[frm.doc.status] || "gray");
		if (frm.doc.is_overdue && frm.doc.status !== "Closed") {
			frm.dashboard.add_comment(__("Overdue by {0} day(s).", [Math.abs(frm.doc.days_remaining || 0)]), "red", true);
		}
		vapt_show_owner_note(frm);

		if (frappe.user.has_role("VAPT Coordinator") || frappe.user.has_role("System Manager")) {
			frm.add_custom_button(__("Change owner"), () => vapt_change_owner(frm), __("Actions"));
		}
		if (frm.doc.status !== "Closed" && frappe.user.has_role(["VAPT Coordinator", "VAPT Team Engineer", "System Manager"])) {
			frm.add_custom_button(__("Add remark"), () => vapt_add_remark(frm), __("Actions"));
		}
	},
});

function vapt_show_owner_note(frm) {
	frappe
		.xcall("timestamp.timestamp.vapt.api.explain_ownership", {
			application: frm.doc.application,
			finding_type: frm.doc.finding_type,
		})
		.then((r) => {
			if (!r) return;
			const text = frappe.utils.escape_html(r.reason || "");
			const extra = frm.doc.owner_overridden
				? " " + __("The default owner ({0}) was overridden. See the history for the reason.", [frappe.utils.escape_html(r.team || "")])
				: "";
			const colour = frm.doc.owner_overridden ? "orange" : "blue";
			frm.dashboard.set_headline_alert(`<div>${text}${extra}</div>`, colour);
		});
}

function vapt_change_owner(frm) {
	frappe.prompt(
		[
			{ fieldname: "team", label: __("New responsible team"), fieldtype: "Link", options: "User Group", reqd: 1, default: frm.doc.responsible_team },
			{ fieldname: "reason", label: __("Reason (required)"), fieldtype: "Small Text", reqd: 1 },
		],
		(v) => {
			frappe
				.xcall("timestamp.timestamp.vapt.api.change_owner", { finding: frm.doc.name, team: v.team, reason: v.reason })
				.then(() => frm.reload_doc());
		},
		__("Change owner"),
		__("Change")
	);
}

function vapt_add_remark(frm) {
	frappe.prompt(
		[{ fieldname: "remark", label: __("Remark"), fieldtype: "Small Text", reqd: 1 }],
		(v) => {
			frappe
				.xcall("timestamp.timestamp.vapt.api.add_remark", { finding: frm.doc.name, remark: v.remark })
				.then(() => frm.reload_doc());
		},
		__("Add remark"),
		__("Save")
	);
}
