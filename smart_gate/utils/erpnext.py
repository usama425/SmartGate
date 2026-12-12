"""Optional ERPNext billing: external bookings of resources with an hourly rate become draft Sales Invoices."""

import frappe
from frappe import _
from frappe.utils import flt

from smart_gate.utils.settings import setting


def has_erpnext() -> bool:
	return "erpnext" in frappe.get_installed_apps()


def get_custom_fields() -> dict:
	return {
		"SmartGate Settings": [
			{
				"fieldname": "billing_section",
				"label": "Billing (ERPNext)",
				"fieldtype": "Section Break",
				"insert_after": "parcel_reminder_days",
			},
			{
				"fieldname": "company",
				"label": "Company",
				"fieldtype": "Link",
				"options": "Company",
				"insert_after": "billing_section",
			},
			{
				"fieldname": "booking_item",
				"label": "Item for Room Hire",
				"fieldtype": "Link",
				"options": "Item",
				"insert_after": "company",
			},
		],
		"SG Booking": [
			{
				"fieldname": "customer",
				"label": "External Customer",
				"fieldtype": "Link",
				"options": "Customer",
				"insert_after": "billing_section",
				"description": "Bills the hours at the resource's hourly rate when the booking is completed.",
			},
			{
				"fieldname": "sales_invoice",
				"label": "Sales Invoice",
				"fieldtype": "Link",
				"options": "Sales Invoice",
				"insert_after": "customer",
				"read_only": 1,
				"no_copy": 1,
			},
		],
	}


def sync_custom_fields():
	if not has_erpnext():
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(get_custom_fields(), ignore_validate=True, update=True)


def booking_invoice(doc) -> str | None:
	if not has_erpnext() or not doc.get("customer") or doc.get("sales_invoice") or not flt(doc.amount):
		return None
	item, company = setting("booking_item"), setting("company")
	if not item or not company:
		doc.add_comment(
			"Comment", _("Not invoiced: set the company and room hire item in SmartGate Settings.")
		)
		return None
	si = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"customer": doc.customer,
			"company": company,
			"posting_date": frappe.utils.getdate(doc.end),
			"due_date": frappe.utils.getdate(doc.end),
			"items": [
				{
					"item_code": item,
					"qty": doc.hours,
					"rate": round(flt(doc.amount) / flt(doc.hours), 2) if flt(doc.hours) else flt(doc.amount),
					"description": _("{0}: {1} ({2})").format(doc.resource, doc.title, doc.name),
				}
			],
		}
	)
	si.run_method("set_missing_values")
	for row in si.items:
		row.rate = round(flt(doc.amount) / flt(doc.hours), 2) if flt(doc.hours) else flt(doc.amount)
	si.run_method("calculate_taxes_and_totals")
	si.flags.ignore_permissions = True
	si.insert()
	frappe.db.set_value("SG Booking", doc.name, "sales_invoice", si.name, update_modified=False)
	return si.name
