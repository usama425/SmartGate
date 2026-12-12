"""Demo data: gates, rooms, desks and parking, visitors with two weeks of visits through the real check-in
code (one refused by the watchlist), visitors expected today, a contractor permit with inducted workers,
bookings past and future (one weekly) and parcels. Emails are not sent for demo visits."""

import random
from datetime import datetime, time, timedelta

import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime, nowdate

from smart_gate.utils import access, visits
from smart_gate.utils.settings import clear_cache

PEOPLE = [("Amira Khan", "Northwind"), ("Ben Cole", "Contoso"), ("Chen Wei", "Fabrikam"), ("Diego Ruiz", "Tailspin"), ("Eva Novak", "Litware"),
	("Femi Ade", "Adatum"), ("Grace Lin", "Northwind"), ("Hugo Brandt", "Proseware"), ("Isla Grey", None), ("Jamal Reed", "Contoso")]  # fmt: skip


def load() -> str:
	if frappe.db.exists("SG Gate", "Main Gate"):
		return _("The demo data is already there.")
	rng = random.Random(23)
	host = frappe.session.user if frappe.session.user != "Guest" else "Administrator"
	site = frappe.db.get_single_value("SmartGate Settings", "default_site") or "Head Office"
	frappe.db.set_single_value("SmartGate Settings", "email_invitations", 0)
	frappe.db.set_value("SG Site", site, "capacity", 80)
	clear_cache()
	try:
		for name, direction in (("Main Gate", "Entry and Exit"), ("Loading Bay", "Entry and Exit")):
			frappe.get_doc(
				{"doctype": "SG Gate", "gate_name": name, "site": site, "direction": direction}
			).insert(ignore_permissions=True)
		resources(site)
		frappe.get_doc(
			{
				"doctype": "SG Watchlist Entry",
				"full_name": "Victor Krane",
				"id_number": "ZX-998877",
				"level": "Refuse Entry",
				"reason": "Trespass notice served in 2025.",
			}
		).insert(ignore_permissions=True)
		count = past_visits(rng, host, site)
		today_visits(host, site)
		contractors(site, host)
		bookings(rng, host)
		parcels(host, site)
	finally:
		frappe.db.set_single_value("SmartGate Settings", "email_invitations", 1)
		clear_cache()
	return _("Demo data created: {0} visits, rooms, a work permit, bookings and parcels.").format(count)


def resources(site):
	for name, kind, capacity, approval, rate in (
		("Boardroom", "Meeting Room", 14, 1, 40),
		("Huddle 1", "Meeting Room", 4, 0, 0),
		("Huddle 2", "Meeting Room", 4, 0, 0),
		("Hot Desk A", "Desk", 1, 0, 0),
		("Hot Desk B", "Desk", 1, 0, 0),
		("Parking P1", "Parking", 1, 0, 0),
		("Parking P2", "Parking", 1, 0, 0),
	):
		frappe.get_doc(
			{
				"doctype": "SG Resource",
				"resource_name": name,
				"resource_type": kind,
				"site": site,
				"capacity": capacity,
				"requires_approval": approval,
				"hourly_rate": rate,
				"buffer_minutes": 10 if kind == "Meeting Room" else 0,
				"max_hours": 8,
				"amenities": "Screen\nVideo call\nWhiteboard" if kind == "Meeting Room" else "",
			}
		).insert(ignore_permissions=True)


def at(day, hour, minute=0):
	return datetime.combine(getdate(day), time(hour, minute))


def shift_times(visit_name: str, check_in, check_out=None):
	frappe.db.set_value("SG Visit", visit_name, {"checked_in_at": check_in, "checked_out_at": check_out})
	for row in frappe.get_all(
		"SG Access Log", filters={"reference_name": visit_name}, fields=["name", "direction"]
	):
		frappe.db.set_value(
			"SG Access Log",
			row.name,
			"event_time",
			check_in if row.direction == "In" else check_out or check_in,
		)


def past_visits(rng, host, site) -> int:
	count = 0
	for back in range(14, 0, -1):
		day = getdate(add_days(nowdate(), -back))
		if day.weekday() >= 5:
			continue
		for name, company in rng.sample(PEOPLE, rng.randint(2, 4)):
			hour = rng.randint(9, 15)
			visitor = visits.find_or_create_visitor(
				name, f"{name.lower().replace(' ', '.')}@example.com", company
			)
			frappe.db.set_value(
				"SG Visitor",
				visitor,
				{"id_type": "National ID", "id_number": f"ID{rng.randint(100000, 999999)}"},
			)
			v = frappe.get_doc(
				{
					"doctype": "SG Visit",
					"visitor": visitor,
					"host": host,
					"site": site,
					"purpose": rng.choice(["Meeting", "Meeting", "Interview", "Audit"]),
					"expected_arrival": at(day, hour),
					"expected_departure": at(day, hour + 2),
				}
			)
			v.insert(ignore_permissions=True)
			if rng.random() < 0.1:
				frappe.db.set_value("SG Visit", v.name, "status", "No Show")
				continue
			visits.check_in(v, "Main Gate", "QR Scan", name)
			v.reload()
			visits.check_out(v, "Main Gate", "QR Scan")
			stay = rng.randint(40, 170)
			shift_times(v.name, at(day, hour, rng.randint(0, 20)), at(day, hour) + timedelta(minutes=stay))
			count += 1
	krane = visits.find_or_create_visitor("Victor Krane", "v.krane@example.com", "Unknown")
	frappe.db.set_value("SG Visitor", krane, {"id_type": "Passport", "id_number": "ZX998877"})
	v = frappe.get_doc(
		{
			"doctype": "SG Visit",
			"visitor": krane,
			"host": host,
			"site": site,
			"purpose": "Meeting",
			"expected_arrival": add_days(now_datetime(), -2),
			"expected_departure": add_days(now_datetime(), -2) + timedelta(hours=1),
		}
	)
	v.insert(ignore_permissions=True)
	visits.check_in(v, "Main Gate", "Manual", "Victor Krane")
	return count + 1


def today_visits(host, site):
	now = now_datetime()
	for i, (name, company) in enumerate(PEOPLE[:4]):
		visitor = visits.find_or_create_visitor(
			name, f"{name.lower().replace(' ', '.')}@example.com", company
		)
		arrival = now + timedelta(hours=i - 1)
		v = frappe.get_doc(
			{
				"doctype": "SG Visit",
				"visitor": visitor,
				"host": host,
				"site": site,
				"purpose": "Meeting",
				"expected_arrival": arrival,
				"expected_departure": arrival + timedelta(hours=1, minutes=30)
				if i
				else arrival + timedelta(minutes=20),
				"guests": [{"guest_name": "Sam Park", "company": company}] if i == 1 else [],
			}
		)
		v.insert(ignore_permissions=True)
		if i == 0:
			visits.check_in(v, "Main Gate", "Badge Code", name)


def contractors(site, host):
	inductions = []
	for name in ("Tom Spark", "Ali Volt"):
		inductions.append(
			frappe.get_doc(
				{
					"doctype": "SG Induction",
					"person_name": name,
					"company": "BrightSpark Electrical",
					"completed_on": add_days(nowdate(), -100),
					"trainer": host,
					"score": 92,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
	permit = frappe.get_doc(
		{
			"doctype": "SG Work Permit",
			"contractor": "BrightSpark Electrical",
			"work_type": "Electrical",
			"site": site,
			"location": "Plant room, level 2",
			"valid_from": add_days(nowdate(), -1),
			"valid_to": add_days(nowdate(), 5),
			"supervisor": host,
			"description": "Replace the main distribution board breakers.",
			"hazards": "Live electrical equipment",
			"workers": [
				{"worker_name": "Tom Spark", "induction": inductions[0]},
				{"worker_name": "Ali Volt", "induction": inductions[1]},
			],
		}
	).insert(ignore_permissions=True)
	for row in permit.checks:
		row.done = 1
	permit.save()
	access.approve(permit)
	permit.reload()
	access.worker_move(permit, permit.workers[0].name, "In", "Loading Bay")


def bookings(rng, host):
	today = getdate(nowdate())
	for back in range(10, 0, -1):
		day = add_days(today, -back)
		if getdate(day).weekday() >= 5:
			continue
		for room in ("Huddle 1", "Huddle 2"):
			hour = rng.randint(9, 15)
			b = frappe.get_doc(
				{
					"doctype": "SG Booking",
					"resource": room,
					"title": rng.choice(["Stand-up", "Client call", "1:1", "Planning"]),
					"organiser": host,
					"start": at(day, hour),
					"end": at(day, hour + 1),
					"attendees": rng.randint(2, 4),
				}
			)
			b.flags.approved = True
			b.insert(ignore_permissions=True)
			frappe.db.set_value(
				"SG Booking",
				b.name,
				{
					"status": "No Show" if rng.random() < 0.15 else "Completed",
					"checked_in_at": at(day, hour, 3),
				},
			)
	start = at(add_days(today, 1), 10)
	weekly = frappe.get_doc(
		{
			"doctype": "SG Booking",
			"resource": "Huddle 1",
			"title": "Weekly team meeting",
			"organiser": host,
			"start": start,
			"end": start + timedelta(hours=1),
			"attendees": 4,
			"recurrence": "Weekly",
			"repeat_until": add_days(today, 29),
		}
	)
	weekly.insert(ignore_permissions=True)
	board = frappe.get_doc(
		{
			"doctype": "SG Booking",
			"resource": "Boardroom",
			"title": "Quarterly review with Northwind",
			"organiser": host,
			"start": at(add_days(today, 2), 14),
			"end": at(add_days(today, 2), 16),
			"attendees": 8,
			"visitors": [
				{"visitor_name": "Grace Lin", "company": "Northwind", "email": "grace.lin@example.com"}
			],
		}
	)
	board.insert(ignore_permissions=True)
	frappe.get_doc(
		{
			"doctype": "SG Booking",
			"resource": "Parking P1",
			"title": "Visitor parking",
			"organiser": host,
			"start": at(today, 9),
			"end": at(today, 17),
		}
	).insert(ignore_permissions=True)


def parcels(host, site):
	for carrier, back in (("DHL", 3), ("FedEx", 0), ("Royal Mail", 1)):
		p = frappe.get_doc(
			{
				"doctype": "SG Parcel",
				"recipient": host,
				"carrier": carrier,
				"tracking_number": f"{carrier[:2].upper()}{random.Random(back).randint(10**8, 10**9)}",
				"site": site,
				"storage_location": "Mail room shelf B",
			}
		)
		p.insert(ignore_permissions=True)
		frappe.db.set_value("SG Parcel", p.name, "received_at", add_days(now_datetime(), -back))
		if carrier == "Royal Mail":
			access.collect_parcel(p, None)
