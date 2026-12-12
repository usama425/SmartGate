# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from smart_gate.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	query = {"expected_arrival": ["between", [start, f"{frappe.utils.add_days(end, -1)} 23:59:59"]]}
	for k in ("site", "host", "status"):
		if filters.get(k):
			query[k] = filters[k]
	rows = frappe.get_all(
		"SG Visit",
		filters=query,
		fields=[
			"name",
			"visitor_name",
			"visitor_company",
			"host",
			"purpose",
			"site",
			"status",
			"expected_arrival",
			"checked_in_at",
			"checked_out_at",
			"entry_gate",
			"id_number_masked",
			"walk_in",
			"agreement_accepted",
		],
		order_by="expected_arrival desc",
	)
	for r in rows:
		r.minutes = (
			int((r.checked_out_at - r.checked_in_at).total_seconds() // 60)
			if r.checked_in_at and r.checked_out_at
			else None
		)
		r.guests = frappe.db.count("SG Visit Guest", {"parent": r.name})
	columns = [
		col("Visit", "name", "Link", 140, "SG Visit"),
		col("Visitor", "visitor_name", "Data", 160),
		col("Company", "visitor_company", "Data", 130),
		col("Guests", "guests", "Int", 65),
		col("Host", "host", "Link", 150, "User"),
		col("Purpose", "purpose", "Data", 100),
		col("Site", "site", "Link", 110, "SG Site"),
		col("Status", "status", "Data", 100),
		col("Expected", "expected_arrival", "Datetime", 150),
		col("In", "checked_in_at", "Datetime", 150),
		col("Out", "checked_out_at", "Datetime", 150),
		col("Minutes", "minutes", "Int", 75),
		col("Gate", "entry_gate", "Link", 100, "SG Gate"),
		col("ID", "id_number_masked", "Data", 100),
		col("Walk-in", "walk_in", "Check", 70),
		col("Agreement", "agreement_accepted", "Check", 85),
	]
	summary = [
		{"label": _("Visits"), "value": len(rows), "indicator": "blue"},
		{"label": _("Came"), "value": sum(1 for r in rows if r.checked_in_at), "indicator": "green"},
		{
			"label": _("No-shows"),
			"value": sum(1 for r in rows if r.status == "No Show"),
			"indicator": "orange",
		},
		{"label": _("Refused"), "value": sum(1 for r in rows if r.status == "Denied"), "indicator": "red"},
	]
	return columns, rows, None, None, summary
