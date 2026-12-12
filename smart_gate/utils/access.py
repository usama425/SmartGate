"""Contractors, inductions, roll calls and parcels."""

import frappe
from frappe import _
from frappe.utils import getdate, now_datetime

from smart_gate.utils import permits
from smart_gate.utils.settings import setting_int, today
from smart_gate.utils.visits import log, on_site_people, refresh_site

DEFAULT_CHECKS = {
	"Hot Work": [
		"Fire extinguisher at the work area",
		"Combustibles removed or covered",
		"Fire watch for 30 minutes after work",
	],
	"Work at Height": ["Harness and lanyard inspected", "Area below barricaded", "Rescue plan agreed"],
	"Electrical": ["Circuit isolated and locked out", "Absence of voltage tested", "Insulated tools"],
	"Confined Space": ["Atmosphere tested", "Standby person outside", "Ventilation running"],
	"Excavation": ["Underground services located", "Edges protected", "Safe access and exit"],
	"General": ["PPE worn", "Work area tidy"],
}


def validate_induction(doc) -> None:
	_ok, expires = permits.induction_valid(
		getdate(doc.completed_on), setting_int("induction_months", 12), getdate(today())
	)
	doc.valid_until = expires


def validate_permit(doc) -> None:
	if getdate(doc.valid_to) < getdate(doc.valid_from):
		frappe.throw(_("The permit ends before it starts."))
	if not doc.checks:
		for check in DEFAULT_CHECKS.get(doc.work_type, DEFAULT_CHECKS["General"]):
			doc.append("checks", {"check": check, "mandatory": 1})
	names = [w.worker_name.strip().lower() for w in doc.workers]
	if len(names) != len(set(names)):
		frappe.throw(_("A worker is listed twice."))
	for row in doc.checks:
		if row.done and not row.done_by:
			row.done_by = frappe.session.user
		elif not row.done:
			row.done_by = None


def state(doc) -> str:
	return permits.permit_state(doc.status, getdate(doc.valid_from), getdate(doc.valid_to), getdate(today()))


def approve(doc) -> None:
	missing = permits.checklist_complete(
		[{"check": c.check, "mandatory": c.mandatory, "done": c.done} for c in doc.checks]
	)
	if missing:
		frappe.throw(_("Complete these safety checks first: {0}.").format(", ".join(missing)))
	if doc.status not in ("Draft", "Requested", "Suspended"):
		frappe.throw(_("The permit is {0}.").format(_(doc.status)))
	doc.status = "Approved"
	doc.approved_by = frappe.session.user
	doc.approved_on = now_datetime()
	doc.save()


def worker_move(doc, worker_row: str, direction: str, gate=None) -> None:
	row = next((w for w in doc.workers if w.name == worker_row), None)
	if not row:
		frappe.throw(_("Worker not found."))
	if direction == "In":
		if state(doc) != "Active":
			frappe.throw(_("Permit {0} is not active today ({1}).").format(doc.name, _(state(doc))))
		if not row.induction:
			frappe.throw(_("{0} has no safety induction on the permit.").format(row.worker_name))
		valid_until = frappe.db.get_value("SG Induction", row.induction, "valid_until")
		if valid_until and getdate(valid_until) < getdate(today()):
			frappe.throw(
				_("{0}'s safety induction expired on {1}.").format(
					row.worker_name, frappe.utils.formatdate(valid_until)
				)
			)
		if row.on_site:
			frappe.throw(_("{0} is already on site.").format(row.worker_name))
		row.on_site, row.last_in = 1, now_datetime()
	else:
		if not row.on_site:
			frappe.throw(_("{0} is not on site.").format(row.worker_name))
		row.on_site = 0
	doc.flags.ignore_permissions = True
	doc.save()
	log(doc, direction, gate, "Manual", person_type="Contractor", person_name=row.worker_name, site=doc.site)
	refresh_site(doc.site)


def close_permit(doc, note: str | None = None) -> None:
	if any(w.on_site for w in doc.workers):
		frappe.throw(_("Sign every worker out first."))
	doc.status = "Closed"
	doc.closed_on = now_datetime()
	doc.close_note = note
	doc.save()


# ----------------------------------------------------------------------------- roll calls


def start_roll_call(site: str, reason: str = "Drill") -> str:
	doc = frappe.get_doc(
		{
			"doctype": "SG Roll Call",
			"site": site,
			"reason": reason,
			"started_at": now_datetime(),
			"status": "Open",
		}
	)
	for p in on_site_people(site):
		doc.append(
			"people",
			{
				"person_type": p["person_type"],
				"person_name": p["person_name"],
				"company": p.get("company"),
				"host": frappe.utils.get_fullname(p["host"]) if p.get("host") else None,
				"status": "Not Checked",
				"reference_doctype": p["reference_doctype"],
				"reference_name": p["reference_name"],
			},
		)
	doc.insert(ignore_permissions=True)
	return doc.name


def count_roll_call(doc) -> None:
	doc.total = len(doc.people)
	doc.safe = sum(1 for p in doc.people if p.status == "Safe")
	doc.missing = sum(1 for p in doc.people if p.status == "Missing")


# ----------------------------------------------------------------------------- parcels


def receive_parcel(doc) -> None:
	doc.received_at = doc.received_at or now_datetime()
	doc.received_by = doc.received_by or frappe.session.user


def collect_parcel(doc, collected_by: str | None = None) -> None:
	if doc.status != "Received":
		frappe.throw(_("The parcel is {0}.").format(_(doc.status)))
	doc.status = "Collected"
	doc.collected_at = now_datetime()
	doc.collected_by_name = collected_by or frappe.utils.get_fullname(doc.recipient)
	doc.save()
