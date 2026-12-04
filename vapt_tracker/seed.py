"""Sample data: the Security Brigade report for Transact Explorer.

Load it (or reload it, it never makes duplicates) with:

    bench --site vapt.local execute vapt_tracker.seed.load_security_brigade_report

The 16 findings come straight from the report dated 2026-01-29. Owners are set
by the normal rule, so every finding lands with the Cloud Team because
Transact Explorer is flagged "Cloud Team owns application findings too".
"""

import json
import os

import frappe

SEED_FILE = os.path.join(os.path.dirname(__file__), "seed_data", "security_brigade_transact_explorer.json")

# Findings about server configuration rather than application code
SERVER_LEVEL = {"SB-07"}


def _load():
	with open(SEED_FILE, encoding="utf-8") as f:
		return json.load(f)


def _path(url):
	rest = url.split("//", 1)[-1]
	return "/" + rest.split("/", 1)[1] if "/" in rest else url


def load_security_brigade_report():
	from vapt_tracker.install import setup

	data = _load()
	frappe.set_user("Administrator")
	setup()

	vendor = _ensure(
		"VAPT Vendor", {"vendor_name": data["vendor"]["vendor_name"]}, data["vendor"]
	)

	app_data = dict(data["application"])
	app = _ensure("VAPT Application", {"application_name": app_data["application_name"]}, app_data)

	a = data["assessment"]
	existing = frappe.db.get_value(
		"VAPT Assessment", {"application": app, "report_date": a["report_date"]}, "name"
	)
	if existing:
		assessment = existing
	else:
		doc = frappe.get_doc(
			{
				"doctype": "VAPT Assessment",
				"application": app,
				"vendor": vendor,
				"planned_start_date": a["start_date"],
				**a,
			}
		)
		# The report PDF is not attached here, so skip the "attach the report" rule
		frappe.flags.in_import = True
		try:
			doc.insert(ignore_permissions=True)
		finally:
			frappe.flags.in_import = False
		assessment = doc.name

	created = 0
	for f in data["findings"]:
		if frappe.db.exists("VAPT Finding", {"assessment": assessment, "vendor_finding_id": f["vendor_id"]}):
			continue
		first = f["instances"][0]["url"] if f["instances"] else ""
		doc = frappe.get_doc(
			{
				"doctype": "VAPT Finding",
				"assessment": assessment,
				"vendor_finding_id": f["vendor_id"],
				"finding_type": "Server" if f["vendor_id"] in SERVER_LEVEL else "Application",
				"title": f["title"],
				"affected_item": _path(first) if first else app_data["application_name"],
				"severity": f["severity"],
				"cvss_score": f["cvss_score"],
				"cvss_vector": f["cvss_vector"],
				"cause": f["cause"],
				"impact": f["impact"],
				"responsibility": f["responsibility"],
				"difficulty": f["difficulty"],
				"description": f["description"],
				"recommendation": f["recommendation"],
				"vendor_status": "Vulnerable",
				"status": "Open",
				"date_identified": a["report_date"],
				"instances": [
					{"url": i["url"], "parameter": i["parameter"], "instance_status": "Vulnerable"}
					for i in f["instances"]
				],
				"references": [
					{"reference_type": r["t"], "reference_id": r["id"], "description": r["d"]}
					for r in f["references"]
				],
			}
		)
		doc.insert(ignore_permissions=True)
		created += 1

	frappe.db.commit()
	print(f"Security Brigade report loaded: {created} new finding(s), assessment {assessment}.")
	return {"assessment": assessment, "created": created}


def _ensure(doctype, filters, values):
	name = frappe.db.get_value(doctype, filters, "name")
	if name:
		return name
	doc = frappe.get_doc({"doctype": doctype, **values})
	doc.insert(ignore_permissions=True)
	return doc.name
