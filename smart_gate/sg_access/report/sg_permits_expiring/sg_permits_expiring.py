# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, cint, date_diff, getdate

from smart_gate.utils.reports import col
from smart_gate.utils.settings import today


def execute(filters=None):
	filters = frappe._dict(filters or {})
	day = getdate(today())
	query = {
		"status": ["in", ["Approved", "Suspended", "Requested"]],
		"valid_to": ["<=", add_days(day, cint(filters.get("days") or 14))],
	}
	if filters.get("site"):
		query["site"] = filters.site
	rows = frappe.get_all(
		"SG Work Permit",
		filters=query,
		fields=["name", "contractor", "work_type", "site", "status", "valid_from", "valid_to", "supervisor"],
		order_by="valid_to asc",
	)
	for r in rows:
		r.days_left = date_diff(r.valid_to, day)
		r.on_site = frappe.db.count("SG Permit Worker", {"parent": r.name, "on_site": 1})
	columns = [
		col("Permit", "name", "Link", 140, "SG Work Permit"),
		col("Contractor", "contractor", "Data", 160),
		col("Work", "work_type", "Data", 120),
		col("Site", "site", "Link", 110, "SG Site"),
		col("Status", "status", "Data", 95),
		col("Valid To", "valid_to", "Date", 95),
		col("Days Left", "days_left", "Int", 80),
		col("Workers on Site", "on_site", "Int", 110),
		col("Responsible", "supervisor", "Link", 150, "User"),
	]
	return columns, rows
