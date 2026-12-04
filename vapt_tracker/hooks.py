app_name = "vapt_tracker"
app_title = "VAPT Tracker"
app_publisher = "Svatantra Information Security"
app_description = "Quarterly VAPT assessment, finding and remediation tracker"
app_email = "security@example.com"
app_license = "mit"

required_apps = ["frappe"]

add_to_apps_screen = [
	{
		"name": "vapt_tracker",
		"logo": "/assets/vapt_tracker/images/logo.svg",
		"title": "VAPT Tracker",
		"route": "/vapt",
	}
]

website_context = {"favicon": "/assets/vapt_tracker/images/logo.svg"}

# The circuit sign-in page replaces Frappe's own login page.
website_route_rules = [
	{"from_route": "/login", "to_route": "vapt_login"},
]

app_include_css = "/assets/vapt_tracker/css/vapt_desk.css"
app_include_js = "/assets/vapt_tracker/js/vapt_desk.js"

on_session_creation = "vapt_tracker.auth.on_session_creation"

after_install = "vapt_tracker.install.after_install"
after_migrate = "vapt_tracker.install.after_migrate"

permission_query_conditions = {
	"VAPT Finding": "vapt_tracker.vapt_tracker.doctype.vapt_finding.vapt_finding.get_permission_query_conditions",
}
has_permission = {
	"VAPT Finding": "vapt_tracker.vapt_tracker.doctype.vapt_finding.vapt_finding.has_permission",
}

scheduler_events = {
	"daily": [
		"vapt_tracker.tasks.refresh_flags",
		"vapt_tracker.tasks.send_overdue_digest",
	],
}
