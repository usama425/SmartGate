"""Emails and bell notifications sent by SmartGate."""

import frappe
from frappe import _
from frappe.utils import get_url

from smart_gate.utils.roles import MANAGER, RECEPTION
from smart_gate.utils.settings import brand_name, today


def users_with(*roles) -> list[str]:
	users = frappe.get_all(
		"Has Role", filters={"role": ["in", roles], "parenttype": "User"}, pluck="parent", distinct=True
	)
	return [
		u for u in users if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")
	]


def alert(users, subject: str, doctype: str, name: str) -> None:
	for user in dict.fromkeys(u for u in users if u):
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"subject": subject,
				"for_user": user,
				"type": "Alert",
				"document_type": doctype,
				"document_name": name,
			}
		).insert(ignore_permissions=True)


def already_alerted(doctype: str, name: str, subject: str) -> bool:
	return bool(
		frappe.db.exists(
			"Notification Log",
			{
				"document_type": doctype,
				"document_name": name,
				"subject": subject,
				"creation": [">=", today()],
			},
		)
	)


def send(recipients, subject: str, template: str, args: dict, reference=None) -> bool:
	recipients = [r for r in dict.fromkeys(recipients or []) if r]
	if not recipients:
		return False
	frappe.sendmail(
		recipients=recipients,
		subject=subject,
		template=template,
		args=dict(args, brand=brand_name()),
		reference_doctype=reference[0] if reference else None,
		reference_name=reference[1] if reference else None,
	)
	return True


def invitation(visit, token: str) -> bool:
	email = frappe.db.get_value("SG Visitor", visit.visitor, "email")
	site = (
		frappe.db.get_value("SG Site", visit.site, ["site_name", "address"], as_dict=True)
		if visit.site
		else None
	)
	return send(
		[email],
		_("Your visit to {0}").format(brand_name()),
		"smart_gate_invitation",
		{
			"doc": visit,
			"link": get_url(f"/visit/{token}"),
			"host": frappe.utils.get_fullname(visit.host),
			"site": site,
		},
		reference=(visit.doctype, visit.name),
	)


def host_arrival(visit) -> None:
	subject = _("{0} has arrived for you").format(visit.visitor_name)
	alert([visit.host], subject, visit.doctype, visit.name)
	send(
		[frappe.db.get_value("User", visit.host, "email")],
		subject,
		"smart_gate_arrival",
		{"doc": visit},
		reference=(visit.doctype, visit.name),
	)


def screening_alert(visit, hits) -> None:
	alert(
		users_with(MANAGER),
		_("Watchlist match at check-in: {0}").format(visit.visitor_name),
		visit.doctype,
		visit.name,
	)


def parcel_arrived(parcel) -> None:
	subject = _("A parcel from {0} is waiting for you at reception").format(parcel.carrier or _("a courier"))
	alert([parcel.recipient], subject, parcel.doctype, parcel.name)
	send(
		[frappe.db.get_value("User", parcel.recipient, "email")],
		subject,
		"smart_gate_parcel",
		{"doc": parcel},
		reference=(parcel.doctype, parcel.name),
	)


def overstay_alerts() -> int:
	from smart_gate.utils.visits import overstays

	count = 0
	for v in overstays():
		subject = _("{0} is {1} minutes past the expected departure").format(v.visitor_name, v.minutes)
		if not already_alerted("SG Visit", v.name, subject):
			alert([v.host, *users_with(RECEPTION)], subject, "SG Visit", v.name)
			count += 1
	return count


def parcel_reminders(days: int) -> int:
	count = 0
	cutoff = frappe.utils.add_days(today(), -days)
	for p in frappe.get_all(
		"SG Parcel",
		filters={"status": "Received", "received_at": ["<", cutoff]},
		fields=["name", "recipient", "carrier"],
	):
		subject = _("Reminder: a parcel from {0} is still at reception").format(p.carrier or _("a courier"))
		if not already_alerted("SG Parcel", p.name, subject):
			alert([p.recipient], subject, "SG Parcel", p.name)
			count += 1
	return count
