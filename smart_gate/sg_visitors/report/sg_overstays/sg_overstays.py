# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import cint, get_datetime, now_datetime

from smart_gate.utils.occupancy import overstay_minutes
from smart_gate.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	query = {
		"checked_in_at": ["between", [start, f"{frappe.utils.add_days(end, -1)} 23:59:59"]],
		"expected_departure": ["is", "set"],
	}
	if filters.get("site"):
		query["site"] = filters.site
	rows = []
	for v in frappe.get_all(
		"SG Visit",
		filters=query,
		fields=["name", "visitor_name", "host", "site", "expected_departure", "checked_out_at", "status"],
	):
		left = get_datetime(v.checked_out_at) if v.checked_out_at else now_datetime()
		minutes = overstay_minutes(get_datetime(v.expected_departure), left)
		if minutes >= cint(filters.get("min_minutes") or 15):
			v.minutes = minutes
			v.still_on_site = 1 if v.status == "Checked In" else 0
			rows.append(v)
	rows.sort(key=lambda r: -r.minutes)
	columns = [
		col("Visit", "name", "Link", 140, "SG Visit"),
		col("Visitor", "visitor_name", "Data", 170),
		col("Host", "host", "Link", 160, "User"),
		col("Site", "site", "Link", 110, "SG Site"),
		col("Expected Out", "expected_departure", "Datetime", 150),
		col("Checked Out", "checked_out_at", "Datetime", 150),
		col("Minutes Over", "minutes", "Int", 105),
		col("Still on Site", "still_on_site", "Check", 100),
	]
	return columns, rows
