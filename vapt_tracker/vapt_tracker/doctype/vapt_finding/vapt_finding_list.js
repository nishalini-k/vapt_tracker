frappe.listview_settings["VAPT Finding"] = {
	add_fields: ["status", "severity", "is_overdue"],
	get_indicator(doc) {
		if (doc.is_overdue && doc.status !== "Closed") return [__("Overdue"), "red", "is_overdue,=,1"];
		return [__(doc.status), vapt_tracker.status_color(doc.status), "status,=," + doc.status];
	},
};
