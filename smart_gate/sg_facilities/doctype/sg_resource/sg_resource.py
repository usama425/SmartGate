# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_time


class SGResource(Document):
	def validate(self):
		if self.open_from and self.open_to and get_time(self.open_to) <= get_time(self.open_from):
			frappe.throw(_("The resource closes before it opens."))

	@frappe.whitelist()
	def free_slots(self, day: str, minutes=30):
		from smart_gate.utils import booking
		from smart_gate.utils.facilities import busy

		day = frappe.utils.getdate(day)
		start = frappe.utils.get_datetime(f"{day} 00:00:00")
		taken = [(s, e) for _n, s, e in busy(self.name, start, start)]
		slots = booking.free_slots(
			day,
			get_time(self.open_from or "08:00:00"),
			get_time(self.open_to or "20:00:00"),
			taken,
			int(minutes),
			self.buffer_minutes or 0,
		)
		return [{"start": str(s), "end": str(e)} for s, e in slots]
