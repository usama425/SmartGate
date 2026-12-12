"""Integration tests for SmartGate (need a site):
bench --site <site> run-tests --app smart_gate --module smart_gate.tests.test_smart_gate"""

from datetime import timedelta

import frappe
from frappe.utils import add_days, get_datetime, now_datetime, nowdate

try:
	from frappe.tests import IntegrationTestCase
except ImportError:  # Frappe v14
	from frappe.tests.utils import FrappeTestCase as IntegrationTestCase

from smart_gate.utils import access, facilities, visits
from smart_gate.utils.settings import clear_cache

SITE = "_SG Test Site"


def ensure_masters():
	if not frappe.db.exists("SG Site", SITE):
		frappe.get_doc({"doctype": "SG Site", "site_name": SITE, "capacity": 3}).insert()
	if not frappe.db.exists("SG Resource", "_SG Room"):
		frappe.get_doc(
			{
				"doctype": "SG Resource",
				"resource_name": "_SG Room",
				"site": SITE,
				"capacity": 6,
				"open_from": "08:00:00",
				"open_to": "20:00:00",
				"buffer_minutes": 15,
				"max_hours": 4,
			}
		).insert()
	frappe.db.set_single_value(
		"SmartGate Settings",
		{"email_invitations": 0, "capture_id": 1, "screen_watchlist": 1, "release_minutes": 15},
	)
	clear_cache()


def visit(name="Test Visitor", id_number="ID-1", purpose="Meeting", minutes_from_now=0, **kw):
	frappe.flags.smart_gate_links = {}
	visitor = visits.find_or_create_visitor(name, f"{name.lower().replace(' ', '.')}@test.example.com")
	frappe.db.set_value("SG Visitor", visitor, {"id_type": "Passport", "id_number": id_number})
	arrival = now_datetime() + timedelta(minutes=minutes_from_now)
	return frappe.get_doc(
		dict(
			{
				"doctype": "SG Visit",
				"visitor": visitor,
				"host": "Administrator",
				"site": SITE,
				"purpose": purpose,
				"expected_arrival": arrival,
				"expected_departure": arrival + timedelta(hours=1),
			},
			**kw,
		)
	).insert()


class SmartGateTestCase(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		ensure_masters()
		self.addCleanup(clear_cache)
		self.addCleanup(setattr, frappe.flags, "smart_gate_links", None)


class TestVisits(SmartGateTestCase):
	def test_pass_and_check_in_out(self):
		v = visit()
		self.assertTrue(v.badge_code)
		token = frappe.flags.smart_gate_links[v.name]
		self.assertEqual(visits.page_visit(token).name, v.name)
		self.assertEqual(visits.find_visit(visits.qr_payload(v))[0], v.name)
		self.assertEqual(visits.find_visit(v.badge_code)[0], v.name)
		with self.assertRaises(frappe.ValidationError):
			visits.check_in(v)  # Meeting needs the agreement
		self.assertTrue(visits.pre_check_in(token, {"agreement_name": "Test Visitor"})["ok"])
		v.reload()
		r = visits.check_in(v, method="QR Scan")
		self.assertEqual(r["status"], "Checked In")
		self.assertIn(v.name, [p["reference_name"] for p in visits.on_site_people(SITE)])
		self.assertEqual(frappe.db.count("SG Access Log", {"reference_name": v.name, "direction": "In"}), 1)
		v.reload()
		visits.check_out(v)
		self.assertEqual(frappe.db.get_value("SG Visit", v.name, "status"), "Checked Out")

	def test_watchlist_refuses_entry(self):
		if not frappe.db.exists("SG Watchlist Entry", {"full_name": "Bad Actor"}):
			frappe.get_doc(
				{
					"doctype": "SG Watchlist Entry",
					"full_name": "Bad Actor",
					"id_number": "BAD-1",
					"level": "Refuse Entry",
					"reason": "test",
				}
			).insert()
		v = visit("Someone Else", id_number="bad1")
		r = visits.check_in(v, agreement_name="x")
		self.assertEqual(r["status"], "Denied")
		self.assertEqual(r["hits"][0]["why"], "same ID number")

	def test_capacity_and_early_arrival(self):
		early = visit("Early Bird", id_number="E-1", minutes_from_now=180)
		with self.assertRaises(frappe.ValidationError):
			visits.check_in(early, agreement_name="x")
		for n in range(3):
			v = visit(f"Crowd {n}", id_number=f"C-{n}")
			if visits.on_site_count(SITE) < 3:
				visits.check_in(v, agreement_name="x")
		extra = visit("One Too Many", id_number="C-9")
		with self.assertRaises(frappe.ValidationError):
			visits.check_in(extra, agreement_name="x")

	def test_no_shows(self):
		v = visit("Absent", id_number="A-1")
		frappe.db.set_value("SG Visit", v.name, "expected_arrival", add_days(now_datetime(), -2))
		visits.mark_no_shows()
		self.assertEqual(frappe.db.get_value("SG Visit", v.name, "status"), "No Show")


class TestContractors(SmartGateTestCase):
	def test_permit_flow(self):
		good = frappe.get_doc(
			{"doctype": "SG Induction", "person_name": "Ok Worker", "completed_on": nowdate()}
		).insert()
		old = frappe.get_doc(
			{
				"doctype": "SG Induction",
				"person_name": "Old Worker",
				"completed_on": add_days(nowdate(), -800),
			}
		).insert()
		permit = frappe.get_doc(
			{
				"doctype": "SG Work Permit",
				"contractor": "_SG Sparks",
				"work_type": "Hot Work",
				"site": SITE,
				"valid_from": nowdate(),
				"valid_to": add_days(nowdate(), 2),
				"description": "Weld a bracket",
				"workers": [
					{"worker_name": "Ok Worker", "induction": good.name},
					{"worker_name": "Old Worker", "induction": old.name},
				],
			}
		).insert()
		self.assertEqual(len(permit.checks), 3)
		with self.assertRaises(frappe.ValidationError):
			access.approve(permit)
		for c in permit.checks:
			c.done = 1
		permit.save()
		access.approve(permit)
		permit.reload()
		access.worker_move(permit, permit.workers[0].name, "In")
		permit.reload()
		with self.assertRaises(frappe.ValidationError):
			access.worker_move(permit, permit.workers[1].name, "In")
		roll = frappe.get_doc("SG Roll Call", access.start_roll_call(SITE))
		self.assertIn("Ok Worker", [p.person_name for p in roll.people])
		with self.assertRaises(frappe.ValidationError):
			access.close_permit(permit)
		access.worker_move(permit, permit.workers[0].name, "Out")
		permit.reload()
		access.close_permit(permit, "done")
		self.assertEqual(frappe.db.get_value("SG Work Permit", permit.name, "status"), "Closed")


class TestBookings(SmartGateTestCase):
	def book(self, start, hours=1, **kw):
		return frappe.get_doc(
			dict(
				{
					"doctype": "SG Booking",
					"resource": "_SG Room",
					"title": "T",
					"start": start,
					"end": start + timedelta(hours=hours),
				},
				**kw,
			)
		).insert()

	def test_conflicts_buffer_and_rules(self):
		day = get_datetime(f"{add_days(nowdate(), 3)} 10:00:00")
		frappe.db.delete("SG Booking", {"resource": "_SG Room"})
		self.book(day)
		with self.assertRaises(frappe.ValidationError):
			self.book(day + timedelta(minutes=30))
		with self.assertRaises(frappe.ValidationError):
			self.book(day + timedelta(minutes=70))  # inside the 15 minute buffer
		self.book(day + timedelta(minutes=80))
		with self.assertRaises(frappe.ValidationError):
			self.book(day.replace(hour=13), hours=5)  # longer than 4 hours
		with self.assertRaises(frappe.ValidationError):
			self.book(day.replace(hour=19, minute=30))  # past closing time

	def test_repeats_visitors_and_release(self):
		frappe.db.delete("SG Booking", {"resource": "_SG Room"})
		start = get_datetime(f"{add_days(nowdate(), 1)} 15:00:00")
		b = self.book(
			start,
			recurrence="Weekly",
			repeat_until=add_days(nowdate(), 22),
			visitors=[{"visitor_name": "Guest One", "email": "guest.one@test.example.com"}],
		)
		self.assertEqual(frappe.db.count("SG Booking", {"recurring_parent": b.name}), 3)
		b.reload()
		self.assertTrue(b.visitors[0].visit)
		self.assertEqual(frappe.db.get_value("SG Visit", b.visitors[0].visit, "booking"), b.name)
		self.assertEqual(facilities.cancel(b, "moved", series=True), 4)
		past = self.book(get_datetime(f"{nowdate()} 08:00:00"))
		frappe.db.set_value("SG Booking", past.name, "start", now_datetime() - timedelta(minutes=30))
		facilities.release_no_shows()
		self.assertEqual(frappe.db.get_value("SG Booking", past.name, "status"), "No Show")
