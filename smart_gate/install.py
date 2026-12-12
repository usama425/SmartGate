"""Install SmartGate: roles, a main site, visit purposes and optional ERPNext billing fields."""

import frappe
from frappe import _

from smart_gate.utils.roles import ROLES
from smart_gate.utils.settings import SETTINGS, clear_cache

PURPOSES = [
	("Meeting", "Blue", 1, 0, 0),
	("Interview", "Green", 1, 1, 0),
	("Delivery", "Grey", 0, 0, 0),
	("Maintenance", "Orange", 1, 1, 1),
	("Audit", "Purple", 1, 1, 0),
]


def after_install():
	create_roles()
	sync_custom_fields()
	create_masters()
	frappe.db.commit()
	print(_("SmartGate installed. Add your sites, gates and rooms, then give hosts the SG Host role."))


def after_migrate():
	sync_custom_fields()


def sync_custom_fields():
	from smart_gate.utils.erpnext import sync_custom_fields as sync

	sync()


def before_uninstall():
	from smart_gate.utils.erpnext import get_custom_fields

	for doctype, fields in get_custom_fields().items():
		for field in fields:
			frappe.db.delete("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})


def before_tests():
	frappe.clear_cache()
	after_install()


def create_roles():
	for role, desk_access in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk_access}).insert(
				ignore_permissions=True
			)
	clear_cache()


def create_masters():
	for purpose, colour, agreement, escort, induction in PURPOSES:
		if not frappe.db.exists("SG Visit Purpose", purpose):
			frappe.get_doc(
				{
					"doctype": "SG Visit Purpose",
					"purpose": purpose,
					"badge_colour": colour,
					"needs_agreement": agreement,
					"needs_escort": escort,
					"needs_induction": induction,
				}
			).insert(ignore_permissions=True)
	if not frappe.db.exists("SG Site", "Head Office"):
		frappe.get_doc({"doctype": "SG Site", "site_name": "Head Office", "capacity": 0}).insert(
			ignore_permissions=True
		)
	settings = frappe.get_single(SETTINGS)
	if not settings.default_site:
		settings.default_site = "Head Office"
		settings.flags.ignore_permissions = True
		settings.save()
	clear_cache()
