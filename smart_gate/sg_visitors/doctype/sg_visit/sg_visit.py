# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from smart_gate.utils import visits


class SGVisit(Document):
	def validate(self):
		visits.validate_visit(self)

	def after_insert(self):
		visits.after_insert(self)

	def on_trash(self):
		if self.checked_in_at:
			frappe.throw(_("The visit took place; cancel it instead of deleting it."))

	@frappe.whitelist()
	def check_in_now(
		self,
		agreement_name: str | None = None,
		id_type: str | None = None,
		id_number: str | None = None,
		gate: str | None = None,
	):
		from smart_gate.utils.roles import require_front_desk

		require_front_desk()
		return visits.check_in(self, gate, "Manual", agreement_name, id_type, id_number)

	@frappe.whitelist()
	def check_out_now(self, gate: str | None = None):
		from smart_gate.utils.roles import require_front_desk

		require_front_desk()
		visits.check_out(self, gate)

	@frappe.whitelist()
	def cancel_visit(self, reason: str | None = None):
		if self.status not in ("Expected", "No Show"):
			frappe.throw(_("Only expected visits can be cancelled."))
		self.status = "Cancelled"
		self.notes = ((self.notes or "") + "\n" + _("Cancelled: {0}").format(reason or "")).strip()
		self.save()

	@frappe.whitelist()
	def resend_pass(self):
		from smart_gate.utils.notify import invitation

		invitation(self, visits.issue_pass(self))
