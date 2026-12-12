# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from smart_gate.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	query = {"received_at": ["between", [start, f"{frappe.utils.add_days(end, -1)} 23:59:59"]]}
	if filters.get("site"):
		query["site"] = filters.site
	rows = frappe.get_all(
		"SG Parcel",
		filters=query,
		fields=["name", "recipient", "carrier", "status", "received_at", "collected_at", "storage_location"],
		order_by="received_at desc",
	)
	now = frappe.utils.now_datetime()
	for r in rows:
		r.hours = (
			round(((r.collected_at or now) - r.received_at).total_seconds() / 3600, 1)
			if r.received_at
			else None
		)
	columns = [
		col("Parcel", "name", "Link", 140, "SG Parcel"),
		col("Recipient", "recipient", "Link", 170, "User"),
		col("Carrier", "carrier", "Data", 110),
		col("Status", "status", "Data", 90),
		col("Received", "received_at", "Datetime", 150),
		col("Collected", "collected_at", "Datetime", 150),
		col("Hours Waiting", "hours", "Float", 105),
		col("Location", "storage_location", "Data", 110),
	]
	done = [r.hours for r in rows if r.status == "Collected" and r.hours is not None]
	summary = [
		{
			"label": _("Waiting"),
			"value": sum(1 for r in rows if r.status == "Received"),
			"indicator": "orange",
		},
		{
			"label": _("Average hours to collect"),
			"value": round(sum(done) / len(done), 1) if done else 0,
			"indicator": "blue",
		},
	]
	return columns, rows, None, None, summary
