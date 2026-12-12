# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from smart_gate.utils import access


class SGParcel(Document):
	def validate(self):
		access.receive_parcel(self)

	def after_insert(self):
		from smart_gate.utils.notify import parcel_arrived

		parcel_arrived(self)

	@frappe.whitelist()
	def collect(self, collected_by: str | None = None):
		from smart_gate.utils.roles import require_front_desk

		require_front_desk()
		access.collect_parcel(self, collected_by)
