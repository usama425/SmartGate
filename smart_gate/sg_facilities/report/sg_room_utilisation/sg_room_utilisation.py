# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, get_datetime, get_time, getdate

from smart_gate.utils import booking
from smart_gate.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	days = [getdate(add_days(start, i)) for i in range((getdate(end) - getdate(start)).days)]
	query = {"is_active": 1}
	for k in ("site", "resource_type"):
		if filters.get(k):
			query[k] = filters[k]
	rows = []
	for r in frappe.get_all(
		"SG Resource",
		filters=query,
		fields=["name", "resource_type", "site", "capacity", "open_from", "open_to"],
	):
		books = frappe.get_all(
			"SG Booking",
			filters={"resource": r.name, "start": [">=", start], "end": ["<=", f"{end} 00:00:00"]},
			fields=["start", "end", "status", "attendees"],
		)
		used = [
			(get_datetime(b.start), get_datetime(b.end))
			for b in books
			if b.status in ("Confirmed", "Checked In", "Completed")
		]
		r.bookings = len(books)
		r.no_shows = sum(1 for b in books if b.status == "No Show")
		r.cancelled = sum(1 for b in books if b.status == "Cancelled")
		r.hours = round(sum(booking.hours(s, e) for s, e in used), 1)
		r.utilisation = booking.utilisation(
			used, get_time(r.open_from or "08:00:00"), get_time(r.open_to or "20:00:00"), days
		)
		held = [b.attendees for b in books if b.status in ("Checked In", "Completed") and b.attendees]
		r.fill = round(100 * sum(held) / (len(held) * r.capacity), 1) if held and r.capacity else None
		rows.append(r)
	rows.sort(key=lambda r: -r.utilisation)
	columns = [
		col("Resource", "name", "Link", 170, "SG Resource"),
		col("Type", "resource_type", "Data", 110),
		col("Site", "site", "Link", 110, "SG Site"),
		col("Bookings", "bookings", "Int", 85),
		col("Hours Used", "hours", "Float", 95),
		col("Utilisation %", "utilisation", "Percent", 110),
		col("Seats Filled %", "fill", "Percent", 110),
		col("No-Shows", "no_shows", "Int", 85),
		col("Cancelled", "cancelled", "Int", 85),
	]
	chart = {
		"data": {
			"labels": [r.name for r in rows[:15]],
			"datasets": [{"name": _("Utilisation %"), "values": [r.utilisation for r in rows[:15]]}],
		},
		"type": "bar",
		"colors": ["#0e7490"],
	}
	return columns, rows, None, chart if rows else None
