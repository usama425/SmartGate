# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from smart_gate.utils import access


class SGInduction(Document):
	def validate(self):
		access.validate_induction(self)
