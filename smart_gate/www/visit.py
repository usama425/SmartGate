import frappe
from frappe import _

from smart_gate.utils import visits
from smart_gate.utils.settings import brand_name, setting

no_cache = 1


def qr_svg(payload: str) -> str:
	import io

	import pyqrcode

	stream = io.BytesIO()
	pyqrcode.create(payload, error="M").svg(
		stream, scale=4, xmldecl=False, svgclass="sg-qr", lineclass=None, omithw=True, quiet_zone=2
	)
	return stream.getvalue().decode()


def get_context(context):
	context.no_cache = 1
	context.brand = brand_name()
	token = frappe.form_dict.token or ""
	doc = visits.page_visit(token)
	context.token = token
	context.title = _("Your visit")
	if not doc or doc.status in ("Cancelled", "Denied"):
		context.visit = None
		context.reason = _("This pass is not valid. Please contact the person you are visiting.")
		return context
	context.reason = None
	site = (
		frappe.db.get_value("SG Site", doc.site, ["site_name", "address"], as_dict=True) if doc.site else None
	)
	context.visit = {
		"name": doc.name,
		"status": doc.status,
		"visitor": doc.visitor_name,
		"host": frappe.utils.get_fullname(doc.host),
		"site": site.site_name if site else "",
		"address": site.address if site else "",
		"arrival": doc.expected_arrival,
		"departure": doc.expected_departure,
		"badge_code": doc.badge_code or "",
		"agreed": bool(doc.agreement_accepted),
		"open": doc.status == "Expected",
	}
	context.qr = qr_svg(visits.qr_payload(doc)) if doc.status in ("Expected", "Checked In") else ""
	context.agreement = setting("nda_text") or ""
	return context
