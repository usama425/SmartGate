"""Bookings on the database: rules, conflicts, approval, repeats, visitors, check-in, auto-release and
utilisation."""

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import add_days, flt, get_datetime, get_time, getdate, now_datetime

from smart_gate.utils import booking as calc
from smart_gate.utils.settings import setting_int, today

LIVE = ("Requested", "Confirmed", "Checked In")


def resource(name: str):
	return frappe.get_cached_doc("SG Resource", name)


def busy(resource_name: str, start, end, exclude: str | None = None) -> list[tuple]:
	rows = frappe.get_all(
		"SG Booking",
		filters={
			"resource": resource_name,
			"status": ["in", list(LIVE)],
			"name": ["!=", exclude or ""],
			"start": ["<", end + timedelta(days=1)],
			"end": [">", start - timedelta(days=1)],
		},
		fields=["name", "start", "end"],
	)
	return [(r.name, get_datetime(r.start), get_datetime(r.end)) for r in rows]


def validate_booking(doc) -> None:
	res = resource(doc.resource)
	if not res.is_active:
		frappe.throw(_("{0} cannot be booked.").format(doc.resource))
	start, end = get_datetime(doc.start), get_datetime(doc.end)
	problems = calc.check_rules(
		start,
		end,
		get_time(res.open_from) if res.open_from else None,
		get_time(res.open_to) if res.open_to else None,
		flt(res.max_hours),
		setting_int("min_booking_minutes", 15),
	)
	if doc.is_new() and getdate(start) > getdate(add_days(today(), setting_int("advance_days", 60))):
		problems.append(
			_("Bookings can be made up to {0} days ahead").format(setting_int("advance_days", 60))
		)
	if res.capacity and doc.attendees and doc.attendees > res.capacity:
		problems.append(_("{0} holds {1} people").format(res.resource_name, res.capacity))
	if problems:
		frappe.throw("<br>".join(_(p) for p in problems))
	if doc.status in LIVE:
		clash = calc.conflicts(start, end, busy(doc.resource, start, end, doc.name), res.buffer_minutes or 0)
		if clash:
			frappe.throw(_("{0} is already booked then ({1}).").format(doc.resource, ", ".join(clash)))
	if doc.is_new() and doc.status == "Confirmed" and res.requires_approval and not doc.flags.approved:
		doc.status = "Requested"
	doc.hours = calc.hours(start, end)
	doc.amount = round(doc.hours * flt(res.hourly_rate), 2) if doc.get("customer") else 0


def make_repeats(doc) -> list[str]:
	"""Bookings for the repeats of a recurring booking; clashing ones are skipped and listed."""
	if doc.recurrence in (None, "", "None") or doc.recurring_parent or not doc.repeat_until:
		return []
	made, skipped = [], []
	for s, e in calc.occurrences(
		get_datetime(doc.start),
		get_datetime(doc.end),
		doc.recurrence,
		getdate(doc.repeat_until),
		bool(doc.weekdays_only),
	)[1:]:
		copy = frappe.copy_doc(doc)
		copy.update(
			{"start": s, "end": e, "recurring_parent": doc.name, "recurrence": "None", "repeat_until": None}
		)
		copy.set("visitors", [])
		try:
			copy.insert(ignore_permissions=True)
			made.append(copy.name)
		except frappe.ValidationError:
			frappe.clear_last_message() if hasattr(frappe, "clear_last_message") else None
			skipped.append(str(s))
	if skipped:
		frappe.msgprint(
			_("These repeats clash with other bookings and were skipped: {0}").format(", ".join(skipped)),
			alert=True,
		)
	return made


def register_visitors(doc) -> None:
	from smart_gate.utils.visits import find_or_create_visitor

	if doc.status not in ("Confirmed", "Checked In"):
		return
	site = resource(doc.resource).site
	for row in doc.visitors:
		if row.visit:
			continue
		visit = frappe.get_doc(
			{
				"doctype": "SG Visit",
				"visitor": find_or_create_visitor(row.visitor_name, row.email, row.company),
				"host": doc.organiser,
				"site": site,
				"expected_arrival": doc.start,
				"expected_departure": doc.end,
				"booking": doc.name,
				"notes": _("Meeting: {0} in {1}").format(doc.title, doc.resource),
			}
		)
		visit.insert(ignore_permissions=True)
		row.db_set("visit", visit.name, update_modified=False)


def check_in(doc) -> None:
	if doc.status != "Confirmed":
		frappe.throw(_("The booking is {0}.").format(_(doc.status)))
	start = get_datetime(doc.start)
	if now_datetime() < start - timedelta(minutes=15):
		frappe.throw(_("Check in from 15 minutes before the start."))
	doc.status = "Checked In"
	doc.checked_in_at = now_datetime()
	doc.save()


def cancel(doc, reason: str | None = None, series: bool = False) -> int:
	count = 0
	targets = [doc]
	if series:
		parent = doc.recurring_parent or doc.name
		targets += [
			frappe.get_doc("SG Booking", n)
			for n in frappe.get_all(
				"SG Booking",
				filters={
					"recurring_parent": parent,
					"start": [">=", doc.start],
					"name": ["!=", doc.name],
					"status": ["in", list(LIVE)],
				},
				pluck="name",
			)
		]
	for b in targets:
		if b.status not in LIVE:
			continue
		b.status = "Cancelled"
		b.cancel_reason = reason
		b.flags.ignore_permissions = True
		b.save()
		for row in b.visitors:
			if row.visit and frappe.db.get_value("SG Visit", row.visit, "status") == "Expected":
				frappe.db.set_value("SG Visit", row.visit, "status", "Cancelled")
		count += 1
	return count


def release_no_shows() -> int:
	grace = setting_int("release_minutes", 15)
	if not grace:
		return 0
	now = now_datetime()
	count = 0
	for b in frappe.get_all(
		"SG Booking",
		filters={"status": "Confirmed", "start": ["<=", now - timedelta(minutes=grace)]},
		fields=["name", "start"],
	):
		if calc.release_due(get_datetime(b.start), False, now, grace):
			frappe.db.set_value("SG Booking", b.name, "status", "No Show")
			count += 1
	return count


def complete_past() -> int:
	names = frappe.get_all(
		"SG Booking", filters={"status": "Checked In", "end": ["<", now_datetime()]}, pluck="name"
	)
	for name in names:
		frappe.db.set_value("SG Booking", name, "status", "Completed")
		from smart_gate.utils.erpnext import booking_invoice

		booking_invoice(frappe.get_doc("SG Booking", name))
	return len(names)


def refresh_utilisation(resource_name: str) -> None:
	res = resource(resource_name)
	day = getdate(today())
	first = day.replace(day=1)
	days = [first + timedelta(days=i) for i in range((day - first).days + 1)]
	rows = frappe.get_all(
		"SG Booking",
		filters={
			"resource": resource_name,
			"status": ["in", ["Confirmed", "Checked In", "Completed"]],
			"start": [">=", first],
		},
		fields=["start", "end"],
	)
	booked = [(get_datetime(r.start), get_datetime(r.end)) for r in rows]
	value = (
		calc.utilisation(
			booked, get_time(res.open_from or "08:00:00"), get_time(res.open_to or "20:00:00"), days
		)
		if days
		else 0
	)
	frappe.db.set_value(
		"SG Resource",
		resource_name,
		{"utilisation": value, "bookings_this_month": len(rows)},
		update_modified=False,
	)


def board(day, site: str | None = None) -> dict:
	"""Resources and their bookings for one day, for the room board."""
	day = getdate(day)
	filters = {"is_active": 1}
	if site:
		filters["site"] = site
	resources = frappe.get_all(
		"SG Resource",
		filters=filters,
		fields=["name", "resource_type", "capacity", "open_from", "open_to", "requires_approval", "site"],
		order_by="resource_type, name",
	)
	bookings = frappe.get_all(
		"SG Booking",
		filters={
			"resource": ["in", [r.name for r in resources] or [""]],
			"status": ["in", list(LIVE)],
			"start": ["<", add_days(day, 1)],
			"end": [">", day],
		},
		fields=["name", "resource", "title", "organiser", "start", "end", "status"],
	)
	for r in resources:
		r.open_from = str(r.open_from or "08:00:00")[:5]
		r.open_to = str(r.open_to or "20:00:00")[:5]
	for b in bookings:
		b.start, b.end = str(b.start), str(b.end)
	return {"day": str(day), "resources": resources, "bookings": bookings}
