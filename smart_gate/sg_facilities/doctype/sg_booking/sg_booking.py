# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from smart_gate.utils import facilities


class SGBooking(Document):
	def validate(self):
		if not self.organiser:
			self.organiser = frappe.session.user
		facilities.validate_booking(self)

	def after_insert(self):
		facilities.make_repeats(self)

	def on_update(self):
		facilities.register_visitors(self)
		facilities.refresh_utilisation(self.resource)

	@frappe.whitelist()
	def approve(self):
		from smart_gate.utils.roles import require_facilities

		require_facilities()
		if self.status != "Requested":
			frappe.throw(_("Only requested bookings can be approved."))
		self.status = "Confirmed"
		self.flags.approved = True
		self.save()

	@frappe.whitelist()
	def reject(self, reason: str | None = None):
		from smart_gate.utils.roles import require_facilities

		require_facilities()
		self.status = "Rejected"
		self.cancel_reason = reason
		self.save()

	@frappe.whitelist()
	def check_in(self):
		facilities.check_in(self)

	@frappe.whitelist()
	def cancel_booking(self, reason: str | None = None, series: int = 0):
		if frappe.session.user != self.organiser:
			from smart_gate.utils.roles import require_facilities

			require_facilities()
		return facilities.cancel(self, reason, bool(int(series)))
