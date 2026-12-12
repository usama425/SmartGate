# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, get_datetime, getdate

from smart_gate.utils.occupancy import peak
from smart_gate.utils.reports import col


def execute(filters=None):
	"""People on site in each hour of a day, from the access log (visitors, guests and contractors)."""
	filters = frappe._dict(filters or {})
	day = getdate(filters.get("day"))
	query = {"event_time": ["between", [day, f"{day} 23:59:59"]]}
	if filters.get("site"):
		query["site"] = filters.site
	events = frappe.get_all(
		"SG Access Log",
		filters=query,
		fields=["event_time", "direction", "person_name", "reference_name"],
		order_by="event_time asc",
	)
	open_in: dict = {}
	intervals = []
	for ev in events:
		key = (ev.reference_name, ev.person_name)
		if ev.direction == "In":
			open_in[key] = get_datetime(ev.event_time)
		elif key in open_in:
			intervals.append((open_in.pop(key), get_datetime(ev.event_time)))
	intervals += [(t, None) for t in open_in.values()]
	start = get_datetime(f"{day} 06:00:00")
	rows = [
		{"hour": slot.strftime("%H:%M"), "people": count}
		for slot, count in peak(intervals, start, get_datetime(f"{add_days(day, 0)} 22:00:00"))
	]
	columns = [col("Hour", "hour", "Data", 90), col("People on Site", "people", "Int", 130)]
	chart = {
		"data": {
			"labels": [r["hour"] for r in rows],
			"datasets": [{"name": _("People"), "values": [r["people"] for r in rows]}],
		},
		"type": "bar",
		"colors": ["#0e7490"],
	}
	summary = [
		{"label": _("Peak"), "value": max([r["people"] for r in rows] or [0]), "indicator": "blue"},
		{
			"label": _("Check-ins"),
			"value": sum(1 for e in events if e.direction == "In"),
			"indicator": "green",
		},
	]
	return columns, rows, None, chart, summary
