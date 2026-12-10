// Copyright (c) 2026, Sentinel and contributors
// For license information, please see license.txt

frappe.listview_settings["VAPT Finding"] = {
	add_fields: ["status", "severity", "is_overdue"],
	get_indicator(doc) {
		const colours = { "Open": "gray", "Addressed": "blue", "Moved to revalidation": "purple", "Reconfirmation": "orange", "Reopened": "red", "Closed": "green" };
		if (doc.is_overdue && doc.status !== "Closed") return [__("Overdue"), "red", "is_overdue,=,1"];
		return [__(doc.status), colours[doc.status] || "gray", "status,=," + doc.status];
	},
};
