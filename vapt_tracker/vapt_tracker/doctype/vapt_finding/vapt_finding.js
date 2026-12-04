frappe.ui.form.on("VAPT Finding", {
	refresh(frm) {
		frm.add_custom_button(__("Open tracker"), () => vapt_tracker.open_tracker());
		if (frm.is_new()) return;

		frm.page.set_indicator(__(frm.doc.status), vapt_tracker.status_color(frm.doc.status));
		if (frm.doc.is_overdue && frm.doc.status !== "Closed") {
			frm.dashboard.add_comment(__("Overdue by {0} day(s).", [Math.abs(frm.doc.days_remaining || 0)]), "red", true);
		}
		show_owner_note(frm);

		if (frappe.user.has_role("VAPT Coordinator") || frappe.user.has_role("System Manager")) {
			frm.add_custom_button(__("Change owner"), () => change_owner(frm), __("Actions"));
		}
		if (frm.doc.status !== "Closed" && frappe.user.has_role(["VAPT Coordinator", "VAPT Team Engineer", "System Manager"])) {
			frm.add_custom_button(__("Add remark"), () => add_remark(frm), __("Actions"));
		}
	},
});

function show_owner_note(frm) {
	frappe
		.xcall("vapt_tracker.api.explain_ownership", {
			application: frm.doc.application,
			finding_type: frm.doc.finding_type,
		})
		.then((r) => {
			if (!r) return;
			const text = frappe.utils.escape_html(r.reason || "");
			const extra = frm.doc.owner_overridden
				? " " + __("The default owner ({0}) was overridden. See the status log for the reason.", [frappe.utils.escape_html(r.team || "")])
				: "";
			frm.dashboard.set_headline_alert(
				`<div class="vapt-owner-note ${frm.doc.owner_overridden ? "vapt-overridden" : ""}">${text}${extra}</div>`
			);
		});
}

function change_owner(frm) {
	frappe.prompt(
		[
			{ fieldname: "team", label: __("New responsible team"), fieldtype: "Link", options: "Responsible Team", reqd: 1, default: frm.doc.responsible_team },
			{ fieldname: "reason", label: __("Reason (required)"), fieldtype: "Small Text", reqd: 1 },
		],
		(v) => {
			frappe
				.xcall("vapt_tracker.api.change_owner", { finding: frm.doc.name, team: v.team, reason: v.reason })
				.then(() => frm.reload_doc());
		},
		__("Change owner"),
		__("Change")
	);
}

function add_remark(frm) {
	frappe.prompt(
		[{ fieldname: "remark", label: __("Remark"), fieldtype: "Small Text", reqd: 1 }],
		(v) => {
			frappe
				.xcall("vapt_tracker.api.add_remark", { finding: frm.doc.name, remark: v.remark })
				.then(() => frm.reload_doc());
		},
		__("Add remark"),
		__("Save")
	);
}
