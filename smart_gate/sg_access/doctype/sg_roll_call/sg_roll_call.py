# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from smart_gate.utils import access


class SGRollCall(Document):
	def validate(self):
		access.count_roll_call(self)

	@frappe.whitelist()
	def close_roll_call(self):
		if any(p.status == "Not Checked" for p in self.people):
			frappe.throw(_("Mark everyone Safe or Missing first."))
		self.status = "Closed"
		self.closed_at = now_datetime()
		self.save()
