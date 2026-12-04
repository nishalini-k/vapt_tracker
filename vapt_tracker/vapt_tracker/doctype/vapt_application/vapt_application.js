frappe.ui.form.on("VAPT Application", {
	refresh(frm) {
		frm.set_df_property(
			"cloud_owns_application_findings",
			"description",
			__("When ticked, the Cloud Team owns this application's application-level findings as well as its server findings.")
		);
	},
	cloud_owns_application_findings(frm) {
		if (frm.doc.cloud_owns_application_findings) {
			frappe.db.get_single_value("VAPT Settings", "cloud_team").then((t) => {
				if (t) frm.set_value("application_team", t);
			});
		}
	},
});
