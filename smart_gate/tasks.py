"""Scheduled SmartGate work."""

import frappe

from smart_gate.utils.settings import setting_int


def run(steps):
	for label, step in steps:
		try:
			step()
			if not frappe.flags.in_test:
				frappe.db.commit()
		except Exception:
			if not frappe.flags.in_test:
				frappe.db.rollback()
			frappe.log_error(title=f"SmartGate: {label}")
			if frappe.flags.in_test:
				raise


def every_fifteen_minutes():
	from smart_gate.utils import facilities, notify

	run(
		(
			("release unclaimed bookings", facilities.release_no_shows),
			("complete bookings", facilities.complete_past),
			("overstays", notify.overstay_alerts),
		)
	)


def daily():
	from smart_gate.utils import notify, visits

	run(
		(
			("no-shows", visits.mark_no_shows),
			("parcels", lambda: notify.parcel_reminders(setting_int("parcel_reminder_days", 2))),
			("occupancy", lambda: [visits.refresh_site(s) for s in frappe.get_all("SG Site", pluck="name")]),
		)
	)
