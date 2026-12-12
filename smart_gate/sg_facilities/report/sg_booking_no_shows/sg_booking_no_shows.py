# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe

from smart_gate.utils.reports import col, date_range


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start, end = date_range(filters)
	params = {"start": start, "end": end, "organiser": filters.get("organiser") or ""}
	cond = " and organiser = %(organiser)s" if filters.get("organiser") else ""
	rows = frappe.db.sql(
		f"""select organiser, count(*) as bookings, sum(status = 'No Show') as no_shows, sum(status = 'Cancelled') as cancelled,
			sum(status in ('Checked In', 'Completed')) as used
		from `tabSG Booking` where start >= %(start)s and start < %(end)s{cond}
		group by organiser order by no_shows desc""",
		params,
		as_dict=True,
	)
	for r in rows:
		r.no_show_rate = round(100 * r.no_shows / r.bookings, 1) if r.bookings else 0
	columns = [
		col("Organiser", "organiser", "Link", 200, "User"),
		col("Bookings", "bookings", "Int", 85),
		col("Used", "used", "Int", 70),
		col("No-Shows", "no_shows", "Int", 85),
		col("Cancelled", "cancelled", "Int", 85),
		col("No-Show Rate %", "no_show_rate", "Percent", 115),
	]
	return columns, rows
