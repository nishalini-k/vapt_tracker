// Loaded on every desk page. Keeps one tiny helper the form scripts share.
frappe.provide("vapt_tracker");

vapt_tracker.open_tracker = function () {
	window.open("/vapt", "_blank");
};

vapt_tracker.status_color = function (status) {
	return {
		"Open": "gray",
		"Addressed": "blue",
		"Moved to revalidation": "purple",
		"Reconfirmation": "orange",
		"Reopened": "red",
		"Closed": "green",
	}[status] || "gray";
};
