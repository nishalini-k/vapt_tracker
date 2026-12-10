// Copyright (c) 2026, Sentinel and contributors
// For license information, please see license.txt

frappe.ui.form.on("VAPT Application", {
	refresh(frm) {
		frm.set_df_property(
			"cloud_owns_application_findings",
			"description",
			__("When ticked, the Cloud Team owns this application's application-level findings as well as its server findings.")
		);
		if (!frm.is_new()) frm.add_custom_button(__("Open VAPT Dashboard"), () => frappe.set_route("vapt-dashboard", "applications"));
	},
	cloud_owns_application_findings(frm) {
		if (frm.doc.cloud_owns_application_findings) {
			frappe.xcall("timestamp.timestamp.vapt.api.get_cloud_team_name").then((t) => {
				if (t) frm.set_value("application_team", t);
			});
		}
	},
});
