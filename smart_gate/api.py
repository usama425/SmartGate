"""Whitelisted endpoints: the reception desk, the room board, the visitor's own pass page and settings buttons."""

import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_to_date, get_datetime, getdate, now_datetime

from smart_gate.utils import facilities, visits
from smart_gate.utils.roles import require_front_desk, require_manager
from smart_gate.utils.settings import setting, today


def visit_summary(name: str) -> dict:
	v = frappe.get_doc("SG Visit", name)
	visitor = frappe.db.get_value(
		"SG Visitor", v.visitor, ["full_name", "company", "id_number", "photo", "blacklisted"], as_dict=True
	)
	purpose = (
		frappe.db.get_value(
			"SG Visit Purpose",
			v.purpose,
			["needs_agreement", "needs_escort", "needs_induction", "badge_colour"],
			as_dict=True,
		)
		if v.purpose
		else None
	)
	return {
		"name": v.name,
		"status": v.status,
		"visitor": visitor.full_name,
		"company": visitor.company,
		"photo": visitor.photo,
		"has_id": bool(visitor.id_number),
		"blacklisted": visitor.blacklisted,
		"host": frappe.utils.get_fullname(v.host),
		"purpose": v.purpose,
		"needs_agreement": bool(purpose and purpose.needs_agreement),
		"needs_escort": bool(purpose and purpose.needs_escort),
		"agreement_name": v.agreement_name,
		"expected_arrival": str(v.expected_arrival),
		"guests": [g.guest_name for g in v.guests],
		"badge_code": v.badge_code,
	}


@frappe.whitelist()
def reception_data(site: str | None = None):
	require_front_desk()
	site = site or setting("default_site")
	day = getdate(today())
	expected = frappe.get_all(
		"SG Visit",
		filters={
			"status": "Expected",
			"site": site,
			"expected_arrival": ["between", [day, f"{day} 23:59:59"]],
		},
		fields=[
			"name",
			"visitor_name",
			"visitor_company",
			"host",
			"expected_arrival",
			"purpose",
			"agreement_accepted",
		],
		order_by="expected_arrival asc",
	)
	for e in expected:
		e.host_name = frappe.utils.get_fullname(e.host)
		e.expected_arrival = str(e.expected_arrival)
	people = visits.on_site_people(site)
	for p in people:
		p["host_name"] = frappe.utils.get_fullname(p["host"]) if p.get("host") else ""
		p["since"] = str(p.get("since") or "")
	late = {o.name: o.minutes for o in visits.overstays()}
	capacity = frappe.db.get_value("SG Site", site, "capacity") if site else 0
	return {
		"site": site,
		"expected": expected,
		"on_site": people,
		"overstays": late,
		"capacity": capacity,
		"parcels": frappe.db.count("SG Parcel", {"status": "Received", "site": ["in", [site, None, ""]]}),
		"reasons": frappe.get_all("SG Visit Purpose", pluck="name"),
		"agreement": setting("nda_text"),
		"capture_id": bool(frappe.db.get_single_value("SmartGate Settings", "capture_id")),
	}


@frappe.whitelist()
def scan(code: str):
	require_front_desk()
	name, problem = visits.find_visit(code)
	if not name:
		return {"ok": False, "message": problem}
	return {"ok": True, "warning": problem, "visit": visit_summary(name)}


@frappe.whitelist(methods=["POST"])
def desk_check_in(
	visit: str,
	agreement_name: str | None = None,
	id_type: str | None = None,
	id_number: str | None = None,
	gate: str | None = None,
	method: str = "Manual",
):
	require_front_desk()
	doc = frappe.get_doc("SG Visit", visit)
	return visits.check_in(doc, gate, method, agreement_name, id_type, id_number)


@frappe.whitelist(methods=["POST"])
def desk_check_out(visit: str, gate: str | None = None, method: str = "Manual"):
	require_front_desk()
	visits.check_out(frappe.get_doc("SG Visit", visit), gate, method)


@frappe.whitelist(methods=["POST"])
def walk_in(
	full_name: str,
	host: str,
	company: str | None = None,
	phone: str | None = None,
	email: str | None = None,
	purpose: str | None = None,
	site: str | None = None,
	hours=2,
):
	require_front_desk()
	now = now_datetime()
	doc = frappe.get_doc(
		{
			"doctype": "SG Visit",
			"visitor": visits.find_or_create_visitor(full_name, email, company, phone),
			"host": host,
			"purpose": purpose,
			"site": site or setting("default_site"),
			"expected_arrival": now,
			"expected_departure": add_to_date(now, hours=float(hours or 2)),
			"walk_in": 1,
		}
	)
	doc.insert()
	return visit_summary(doc.name)


@frappe.whitelist(methods=["POST"])
def start_roll_call(site: str, reason: str = "Drill"):
	from smart_gate.utils.access import start_roll_call as start

	require_front_desk()
	return start(site, reason)


@frappe.whitelist()
def room_board(day: str | None = None, site: str | None = None):
	return facilities.board(day or today(), site)


@frappe.whitelist(methods=["POST"])
def quick_book(resource: str, start: str, minutes=60, title: str | None = None, attendees=1):
	start_dt = get_datetime(start)
	doc = frappe.get_doc(
		{
			"doctype": "SG Booking",
			"resource": resource,
			"title": title or _("Meeting"),
			"organiser": frappe.session.user,
			"start": start_dt,
			"end": add_to_date(start_dt, minutes=int(minutes or 60)),
			"attendees": int(attendees or 1),
			"status": "Confirmed",
		}
	)
	doc.insert()
	return {"name": doc.name, "status": doc.status}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 10)
def visit_pre_check_in(token: str, data=None):
	if isinstance(data, str):
		data = json.loads(data or "{}")
	return visits.pre_check_in(token, data or {})


@frappe.whitelist(methods=["POST"])
def run_checks():
	from smart_gate.tasks import daily, every_fifteen_minutes

	require_manager()
	every_fifteen_minutes()
	daily()


@frappe.whitelist(methods=["POST"])
def load_demo():
	from smart_gate.utils.demo import load

	require_manager()
	return load()
