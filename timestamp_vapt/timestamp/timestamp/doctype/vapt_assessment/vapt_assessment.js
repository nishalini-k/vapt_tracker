// Copyright (c) 2026, Sentinel and contributors
// For license information, please see license.txt

frappe.ui.form.on("VAPT Assessment", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Open VAPT Dashboard"), () => frappe.set_route("vapt-dashboard", "reports"));
		if (frappe.user.has_role("VAPT Coordinator") || frappe.user.has_role("System Manager")) {
			frm.add_custom_button(__("Import findings from CSV"), () => vapt_import_csv(frm), __("Actions"));
		}
	},
});

function vapt_import_csv(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Import findings from CSV"),
		fields: [
			{ fieldname: "file", label: __("CSV file"), fieldtype: "Attach", reqd: 1 },
			{
				fieldtype: "HTML",
				options: `<p class="text-muted">${__("Required columns: title, finding_type, affected_item, severity. Nothing is saved unless every row is valid.")}</p>`,
			},
		],
		primary_action_label: __("Import"),
		primary_action(v) {
			frappe
				.xcall("timestamp.timestamp.vapt.api.import_findings", { assessment: frm.doc.name, file_url: v.file })
				.then((r) => {
					if (r && r.errors && r.errors.length) {
						frappe.msgprint({ title: __("Nothing was imported"), message: r.errors.map((e) => frappe.utils.escape_html(e)).join("<br>"), indicator: "red" });
						return;
					}
					d.hide();
					frappe.msgprint(__("Imported {0} finding(s).", [(r && r.created) || 0]));
					frm.reload_doc();
				});
		},
	});
	d.show();
}
