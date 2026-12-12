"""Pure tests for passes, screening, bookings, occupancy and permits (no database needed).

Run with: bench --site <site> run-tests --app smart_gate --module smart_gate.tests.test_calculations
"""

import unittest
from datetime import date, datetime, time

from smart_gate.utils import booking, occupancy, passes, permits, screening

D = datetime


class TestPasses(unittest.TestCase):
	def test_sign_and_verify(self):
		payload = passes.sign("SGV-2026-00001", D(2026, 12, 12, 18, 0), "s3cret")
		self.assertTrue(payload.startswith("SG1.SGV-2026-00001.202612121800."))
		self.assertEqual(passes.verify(payload, "s3cret", D(2026, 12, 12, 9)), ("SGV-2026-00001", ""))
		self.assertEqual(passes.verify(payload, "s3cret", D(2026, 12, 13, 9))[1], "the pass has expired")
		self.assertEqual(passes.verify(payload, "other", D(2026, 12, 12, 9))[0], None)
		tampered = payload.replace("00001", "00002")
		self.assertIsNone(passes.verify(tampered, "s3cret", D(2026, 12, 12, 9))[0])
		self.assertEqual(passes.verify("hello", "s3cret", D(2026, 12, 12))[1], "not a SmartGate pass")

	def test_codes_window_mask(self):
		code = passes.code_for("SGV-1", "k")
		self.assertEqual(len(code), 6)
		self.assertEqual(code, passes.code_for("SGV-1", "k"))
		self.assertNotEqual(code, passes.code_for("SGV-2", "k"))
		self.assertTrue(set(code) <= set(passes.ALPHABET))
		start, end = passes.window(D(2026, 12, 12, 10), D(2026, 12, 12, 12))
		self.assertEqual((start, end), (D(2026, 12, 12, 9), D(2026, 12, 12, 16)))
		self.assertEqual(passes.window(D(2026, 12, 12, 10), None)[1], D(2026, 12, 12, 23, 59))
		self.assertEqual(passes.mask_id("AB1234567"), "•••••4567")
		self.assertEqual(passes.mask_id("123"), "123")


class TestScreening(unittest.TestCase):
	def test_hits(self):
		watch = [{"name": "John Smith", "id_number": "X-123"}, {"name": "Maria Lopez", "id_number": None}]
		self.assertEqual(
			screening.screen({"name": "Someone Else", "id_number": "x123"}, watch)[0]["why"], "same ID number"
		)
		self.assertTrue(screening.screen({"name": "Smith, John"}, watch))
		self.assertTrue(screening.screen({"name": "Mr Jon Smith"}, watch, threshold=0.85))
		self.assertFalse(screening.screen({"name": "Joanna Smithers"}, watch))
		self.assertEqual(screening.norm_name("Dr. Lopez Maria"), "lopez maria")


class TestBooking(unittest.TestCase):
	def test_overlaps_and_buffer(self):
		self.assertTrue(
			booking.overlaps(D(2026, 1, 1, 10), D(2026, 1, 1, 11), D(2026, 1, 1, 10, 30), D(2026, 1, 1, 12))
		)
		self.assertFalse(
			booking.overlaps(D(2026, 1, 1, 10), D(2026, 1, 1, 11), D(2026, 1, 1, 11), D(2026, 1, 1, 12))
		)
		self.assertTrue(
			booking.overlaps(
				D(2026, 1, 1, 10), D(2026, 1, 1, 11), D(2026, 1, 1, 11), D(2026, 1, 1, 12), buffer_minutes=15
			)
		)
		found = booking.conflicts(
			D(2026, 1, 1, 10),
			D(2026, 1, 1, 11),
			[("A", D(2026, 1, 1, 9), D(2026, 1, 1, 10)), ("B", D(2026, 1, 1, 10, 45), D(2026, 1, 1, 12))],
		)
		self.assertEqual(found, ["B"])

	def test_rules(self):
		day = date(2026, 1, 1)
		ok = booking.check_rules(D(2026, 1, 1, 9), D(2026, 1, 1, 10), time(8), time(18), max_hours=4)
		self.assertEqual(ok, [])
		self.assertEqual(len(booking.check_rules(D(2026, 1, 1, 7), D(2026, 1, 1, 10), time(8), time(18))), 1)
		self.assertIn(
			"at most 4 hours",
			booking.check_rules(D(2026, 1, 1, 9), D(2026, 1, 1, 14), time(8), time(18), 4)[0],
		)
		self.assertIn("at least", booking.check_rules(D(2026, 1, 1, 9), D(2026, 1, 1, 9, 5), None, None)[0])
		self.assertEqual(
			booking.check_rules(D(2026, 1, 1, 9), D(2026, 1, 1, 9), None, None),
			["The booking ends before it starts"],
		)
		self.assertEqual(day.year, 2026)

	def test_free_slots(self):
		busy = [(D(2026, 1, 1, 10), D(2026, 1, 1, 11)), (D(2026, 1, 1, 11, 15), D(2026, 1, 1, 13))]
		slots = booking.free_slots(date(2026, 1, 1), time(9), time(17), busy, min_minutes=30)
		self.assertEqual(
			slots, [(D(2026, 1, 1, 9), D(2026, 1, 1, 10)), (D(2026, 1, 1, 13), D(2026, 1, 1, 17))]
		)
		padded = booking.free_slots(
			date(2026, 1, 1), time(9), time(17), busy, min_minutes=30, buffer_minutes=15
		)
		self.assertEqual(padded[0], (D(2026, 1, 1, 9), D(2026, 1, 1, 9, 45)))
		self.assertEqual(padded[1][0], D(2026, 1, 1, 13, 15))

	def test_recurrence_release_utilisation(self):
		occ = booking.occurrences(
			D(2026, 1, 1, 9), D(2026, 1, 1, 10), "Daily", date(2026, 1, 5), weekdays_only=True
		)
		self.assertEqual([o[0].day for o in occ], [1, 2, 5])  # 3 and 4 January 2026 are a weekend
		self.assertEqual(
			len(booking.occurrences(D(2026, 1, 1, 9), D(2026, 1, 1, 10), "Weekly", date(2026, 1, 31))), 5
		)
		self.assertTrue(booking.release_due(D(2026, 1, 1, 9), False, D(2026, 1, 1, 9, 16), 15))
		self.assertFalse(booking.release_due(D(2026, 1, 1, 9), True, D(2026, 1, 1, 9, 16), 15))
		self.assertFalse(booking.release_due(D(2026, 1, 1, 9), False, D(2026, 1, 1, 9, 10), 15))
		u = booking.utilisation(
			[(D(2026, 1, 1, 7), D(2026, 1, 1, 10)), (D(2026, 1, 2, 9), D(2026, 1, 2, 13))],
			time(8),
			time(18),
			[date(2026, 1, 1), date(2026, 1, 2)],
		)
		self.assertEqual(u, 30.0)
		self.assertEqual(booking.hours(D(2026, 1, 1, 9), D(2026, 1, 1, 10, 30)), 1.5)


class TestOccupancy(unittest.TestCase):
	def test_on_site_peak_overstay(self):
		events = [
			{"person": "a", "direction": "In", "time": 1},
			{"person": "b", "direction": "In", "time": 2},
			{"person": "a", "direction": "Out", "time": 3},
			{"person": "c", "direction": "In", "time": 4},
		]
		self.assertEqual(occupancy.on_site(events), {"b", "c"})
		intervals = [
			(D(2026, 1, 1, 9), D(2026, 1, 1, 11)),
			(D(2026, 1, 1, 10), None),
			(D(2026, 1, 1, 12), D(2026, 1, 1, 12, 30)),
		]
		peaks = occupancy.peak(intervals, D(2026, 1, 1, 9), D(2026, 1, 1, 13))
		self.assertEqual([c for _s, c in peaks], [1, 2, 1, 2])
		self.assertEqual(occupancy.overstay_minutes(D(2026, 1, 1, 17), D(2026, 1, 1, 18, 30)), 90)
		self.assertEqual(
			occupancy.overstay_minutes(D(2026, 1, 1, 17), D(2026, 1, 1, 18, 30), checked_out=True), 0
		)
		self.assertEqual(occupancy.capacity_left(50, 48), 2)
		self.assertIsNone(occupancy.capacity_left(0, 48))


class TestPermits(unittest.TestCase):
	def test_permits(self):
		self.assertEqual(permits.induction_valid(date(2026, 1, 1), 12, date(2026, 6, 1))[0], True)
		self.assertEqual(permits.induction_valid(date(2025, 1, 1), 12, date(2026, 6, 1))[0], False)
		self.assertEqual(permits.induction_valid(None, 12, date(2026, 6, 1)), (False, None))
		self.assertEqual(
			permits.permit_state("Approved", date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 15)), "Active"
		)
		self.assertEqual(
			permits.permit_state("Approved", date(2026, 1, 1), date(2026, 1, 31), date(2026, 2, 1)), "Expired"
		)
		self.assertEqual(
			permits.permit_state("Approved", date(2026, 1, 10), date(2026, 1, 31), date(2026, 1, 1)),
			"Approved",
		)
		self.assertEqual(
			permits.permit_state("Suspended", date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 15)),
			"Suspended",
		)
		self.assertEqual(
			permits.checklist_complete(
				[
					{"check": "Fire watch", "mandatory": 1, "done": 0},
					{"check": "PPE", "mandatory": 1, "done": 1},
				]
			),
			["Fire watch"],
		)


if __name__ == "__main__":
	unittest.main()
