# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from smart_gate.utils import access


class SGWorkPermit(Document):
	def validate(self):
		access.validate_permit(self)

	@frappe.whitelist()
	def request(self):
		self.status = "Requested"
		self.save()

	@frappe.whitelist()
	def approve(self):
		from smart_gate.utils.roles import require_facilities

		require_facilities()
		access.approve(self)

	@frappe.whitelist()
	def suspend(self):
		from smart_gate.utils.roles import require_facilities

		require_facilities()
		self.status = "Suspended"
		self.save()

	@frappe.whitelist()
	def reject(self):
		from smart_gate.utils.roles import require_facilities

		require_facilities()
		self.status = "Rejected"
		self.save()

	@frappe.whitelist()
	def close_permit(self, note: str | None = None):
		access.close_permit(self, note)

	@frappe.whitelist()
	def worker_move(self, row: str, direction: str, gate: str | None = None):
		from smart_gate.utils.roles import require_front_desk

		require_front_desk()
		access.worker_move(self, row, direction, gate)
