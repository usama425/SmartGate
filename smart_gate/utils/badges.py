"""QR codes for printed badges (exposed to print formats through the jinja hook)."""

import base64
import io


def qr_data_uri(visit: str) -> str:
	"""The visit's signed pass as a QR code image (SVG data URI), for the badge print format."""
	import frappe
	import pyqrcode

	from smart_gate.utils.visits import qr_payload

	doc = frappe.get_doc("SG Visit", visit)
	stream = io.BytesIO()
	pyqrcode.create(qr_payload(doc), error="M").svg(
		stream, scale=3, xmldecl=False, svgclass=None, lineclass=None, omithw=False, quiet_zone=2
	)
	return "data:image/svg+xml;base64," + base64.b64encode(stream.getvalue()).decode()
