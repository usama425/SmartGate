# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class SGVisitor(Document):
	def validate(self):
		if self.email:
			self.email = self.email.strip().lower()
		if not self.blacklisted:
			self.blacklist_reason = None
