"""Visits on the database: pre-registration, passes, screening, check-in and check-out, no-shows and who is
on site."""

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, get_datetime, getdate, now_datetime

from smart_gate.utils import occupancy, passes, permits, screening
from smart_gate.utils.settings import setting, setting_int, site_secret, today

ON_SITE = "Checked In"


def find_or_create_visitor(
	name: str, email: str | None = None, company: str | None = None, phone: str | None = None
) -> str:
	email = (email or "").strip().lower() or None
	if email:
		existing = frappe.db.get_value("SG Visitor", {"email": email})
		if existing:
			return existing
	doc = frappe.get_doc(
		{
			"doctype": "SG Visitor",
			"full_name": name.strip(),
			"email": email,
			"company": company,
			"phone": phone,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def validate_visit(doc) -> None:
	if doc.expected_departure and get_datetime(doc.expected_departure) <= get_datetime(doc.expected_arrival):
		frappe.throw(_("The visit ends before it starts."))
	if not doc.site:
		doc.site = setting("default_site")
	if doc.is_new() and frappe.db.get_value("SG Visitor", doc.visitor, "blacklisted"):
		frappe.throw(_("{0} is not allowed on site.").format(doc.visitor_name or doc.visitor))


def pass_window(doc):
	return passes.window(
		get_datetime(doc.expected_arrival),
		get_datetime(doc.expected_departure) if doc.expected_departure else None,
		setting_int("pass_early_minutes", 60),
		setting_int("pass_grace_hours", 4),
	)


def qr_payload(doc) -> str:
	return passes.sign(doc.name, pass_window(doc)[1], site_secret())


def issue_pass(doc) -> str:
	"""A fresh link token for the visitor page (only its hash is kept) and the typed badge code."""
	from smart_gate.utils.settings import hash_token

	token = frappe.generate_hash(length=32)
	doc.db_set({"token_hash": hash_token(token), "badge_code": passes.code_for(doc.name, site_secret())})
	if frappe.flags.smart_gate_links is not None:
		frappe.flags.smart_gate_links[doc.name] = token
	return token


def after_insert(doc) -> None:
	token = issue_pass(doc)
	if setting_int("email_invitations", 1) and not doc.walk_in:
		from smart_gate.utils.notify import invitation

		invitation(doc, token)


def find_visit(code: str) -> tuple[str | None, str]:
	"""A visit from what the desk scanned or typed: a QR payload, a badge code or a visit name."""
	code = (code or "").strip()
	if not code:
		return None, _("Scan or type a pass.")
	if code.startswith("SG1."):
		name, problem = passes.verify(code, site_secret(), now_datetime())
		return (name if frappe.db.exists("SG Visit", name or "") else None), _(problem) if problem else ""
	name = frappe.db.get_value(
		"SG Visit", {"badge_code": code.upper(), "status": ["in", ["Expected", ON_SITE]]}
	)
	if name:
		return name, ""
	if frappe.db.exists("SG Visit", code):
		return code, ""
	return None, _("No visit found for {0}.").format(code)


def screen(doc) -> list[dict]:
	visitor = frappe.db.get_value(
		"SG Visitor", doc.visitor, ["full_name", "id_number", "blacklisted", "blacklist_reason"], as_dict=True
	)
	hits = []
	if visitor.blacklisted:
		hits.append(
			{
				"full_name": visitor.full_name,
				"level": "Refuse Entry",
				"reason": visitor.blacklist_reason,
				"score": 100,
				"why": "blacklisted",
			}
		)
	if setting_int("screen_watchlist", 1):
		entries = frappe.get_all(
			"SG Watchlist Entry",
			filters={"is_active": 1},
			fields=["full_name", "id_number", "level", "reason"],
		)
		hits += screening.screen(
			{"name": visitor.full_name, "id_number": visitor.id_number},
			[dict(e, name=e.full_name) for e in entries],
		)
	return hits


def induction_ok(name: str, id_number: str | None, on) -> bool:
	filters = {"id_number": id_number} if id_number else {"person_name": name}
	for row in frappe.get_all(
		"SG Induction", filters=filters, fields=["completed_on"], order_by="completed_on desc", limit=1
	):
		return permits.induction_valid(
			getdate(row.completed_on), setting_int("induction_months", 12), getdate(on)
		)[0]
	return False


def check_in(
	doc,
	gate: str | None = None,
	method: str = "Manual",
	agreement_name: str | None = None,
	id_type: str | None = None,
	id_number: str | None = None,
	guests=None,
) -> dict:
	if doc.status == ON_SITE:
		frappe.throw(_("{0} is already checked in.").format(doc.visitor_name))
	if doc.status not in ("Expected", "No Show"):
		frappe.throw(_("The visit is {0}.").format(_(doc.status)))
	start, _end = pass_window(doc)
	now = now_datetime()
	if now < start:
		frappe.throw(
			_("The visit is not until {0}.").format(frappe.utils.format_datetime(doc.expected_arrival))
		)
	if id_number:
		frappe.db.set_value("SG Visitor", doc.visitor, {"id_type": id_type, "id_number": id_number})
	elif setting_int("capture_id", 1) and not frappe.db.get_value("SG Visitor", doc.visitor, "id_number"):
		frappe.throw(_("Record the visitor's ID document."))
	hits = screen(doc)
	if hits:
		doc.screening_result = "\n".join(
			f"{h.get('full_name') or ''}: {h['why']} ({h.get('level') or ''}) {h.get('reason') or ''}".strip()
			for h in hits
		)
		if any(h.get("level") == "Refuse Entry" for h in hits):
			doc.status = "Denied"
			doc.denied_reason = _("Matched the watchlist")
			doc.flags.ignore_permissions = True
			doc.save()
			from smart_gate.utils.notify import screening_alert

			screening_alert(doc, hits)
			return {"status": "Denied", "hits": hits}
	agreement_name = agreement_name or doc.agreement_name
	purpose = frappe.get_cached_doc("SG Visit Purpose", doc.purpose) if doc.purpose else None
	if purpose and purpose.needs_agreement and not agreement_name:
		frappe.throw(_("The visitor must accept the visitor agreement."))
	if purpose and purpose.needs_induction:
		vid = frappe.db.get_value("SG Visitor", doc.visitor, "id_number")
		if not induction_ok(doc.visitor_name, vid, today()):
			frappe.throw(_("{0} has no valid safety induction.").format(doc.visitor_name))
	capacity = cint(frappe.db.get_value("SG Site", doc.site, "capacity"))
	people = 1 + sum(1 for g in (guests or []) if g)
	if capacity and on_site_count(doc.site) + people > capacity:
		frappe.throw(_("The site is full ({0} people).").format(capacity))
	doc.update(
		{
			"status": ON_SITE,
			"checked_in_at": now,
			"entry_gate": gate,
			"agreement_accepted": 1 if agreement_name else 0,
			"agreement_name": agreement_name,
			"id_number_masked": passes.mask_id(frappe.db.get_value("SG Visitor", doc.visitor, "id_number")),
			"id_type": id_type or frappe.db.get_value("SG Visitor", doc.visitor, "id_type"),
		}
	)
	for g in doc.guests:
		if not guests or g.name in guests or g.guest_name in guests:
			g.checked_in = 1
	doc.flags.ignore_permissions = True
	doc.save()
	log(doc, "In", gate, method)
	for g in doc.guests:
		if g.checked_in:
			log(doc, "In", gate, method, person_type="Guest", person_name=g.guest_name)
	frappe.db.set_value(
		"SG Visitor",
		doc.visitor,
		{
			"visits_count": frappe.db.count(
				"SG Visit", {"visitor": doc.visitor, "checked_in_at": ["is", "set"]}
			),
			"last_visit": now,
		},
	)
	refresh_site(doc.site)
	if setting_int("notify_host", 1):
		from smart_gate.utils.notify import host_arrival

		host_arrival(doc)
	return {"status": ON_SITE, "hits": hits, "badge_code": doc.badge_code}


def check_out(doc, gate: str | None = None, method: str = "Manual") -> None:
	if doc.status != ON_SITE:
		frappe.throw(_("{0} is not on site.").format(doc.visitor_name))
	doc.status = "Checked Out"
	doc.checked_out_at = now_datetime()
	doc.exit_gate = gate
	for g in doc.guests:
		if g.checked_in and not g.checked_out:
			g.checked_out = 1
			log(doc, "Out", gate, method, person_type="Guest", person_name=g.guest_name)
	doc.flags.ignore_permissions = True
	doc.save()
	log(doc, "Out", gate, method)
	refresh_site(doc.site)


def log(
	doc, direction: str, gate=None, method="Manual", person_type="Visitor", person_name=None, site=None
) -> None:
	frappe.get_doc(
		{
			"doctype": "SG Access Log",
			"event_time": now_datetime(),
			"direction": direction,
			"person_type": person_type,
			"person_name": person_name or doc.get("visitor_name"),
			"site": site or doc.get("site"),
			"gate": gate,
			"method": method,
			"recorded_by": frappe.session.user,
			"reference_doctype": doc.doctype,
			"reference_name": doc.name,
		}
	).insert(ignore_permissions=True)


def on_site_people(site: str | None = None) -> list[dict]:
	filters = {"status": ON_SITE}
	if site:
		filters["site"] = site
	people = []
	for v in frappe.get_all(
		"SG Visit",
		filters=filters,
		fields=[
			"name",
			"visitor_name",
			"visitor_company",
			"host",
			"checked_in_at",
			"expected_departure",
			"site",
		],
	):
		people.append(
			{
				"person_type": "Visitor",
				"person_name": v.visitor_name,
				"company": v.visitor_company,
				"host": v.host,
				"reference_doctype": "SG Visit",
				"reference_name": v.name,
				"since": v.checked_in_at,
				"expected_departure": v.expected_departure,
			}
		)
		for g in frappe.get_all(
			"SG Visit Guest",
			filters={"parent": v.name, "checked_in": 1, "checked_out": 0},
			fields=["guest_name", "company"],
		):
			people.append(
				{
					"person_type": "Guest",
					"person_name": g.guest_name,
					"company": g.company,
					"host": v.host,
					"reference_doctype": "SG Visit",
					"reference_name": v.name,
					"since": v.checked_in_at,
				}
			)
	worker_filters = {"on_site": 1}
	for w in frappe.get_all(
		"SG Permit Worker",
		filters=dict(worker_filters, parenttype="SG Work Permit"),
		fields=["worker_name", "parent", "last_in"],
	):
		permit = frappe.db.get_value(
			"SG Work Permit", w.parent, ["contractor", "site", "supervisor"], as_dict=True
		)
		if site and permit.site != site:
			continue
		people.append(
			{
				"person_type": "Contractor",
				"person_name": w.worker_name,
				"company": permit.contractor,
				"host": permit.supervisor,
				"reference_doctype": "SG Work Permit",
				"reference_name": w.parent,
				"since": w.last_in,
			}
		)
	return people


def on_site_count(site: str) -> int:
	return len(on_site_people(site))


def refresh_site(site: str | None) -> None:
	if site:
		frappe.db.set_value("SG Site", site, "on_site", on_site_count(site), update_modified=False)


def mark_no_shows(day=None) -> int:
	"""Expected visits whose day has passed without a check-in."""
	cutoff = getdate(day or today())
	names = frappe.get_all(
		"SG Visit", filters={"status": "Expected", "expected_arrival": ["<", cutoff]}, pluck="name"
	)
	for name in names:
		frappe.db.set_value("SG Visit", name, "status", "No Show")
	return len(names)


def overstays(minutes: int | None = None) -> list[dict]:
	limit = setting_int("overstay_minutes", 30) if minutes is None else minutes
	now = now_datetime()
	out = []
	for v in frappe.get_all(
		"SG Visit",
		filters={"status": ON_SITE, "expected_departure": ["is", "set"]},
		fields=["name", "visitor_name", "host", "site", "expected_departure"],
	):
		late = occupancy.overstay_minutes(get_datetime(v.expected_departure), now)
		if late > limit:
			out.append(dict(v, minutes=late))
	return out


def page_visit(token: str):
	from smart_gate.utils.settings import hash_token

	if not token or len(token) < 20:
		return None
	name = frappe.db.get_value("SG Visit", {"token_hash": hash_token(token)})
	return frappe.get_doc("SG Visit", name) if name else None


def pre_check_in(token: str, data: dict) -> dict:
	"""From the visitor's own page before arriving: ID details and the agreement."""
	doc = page_visit(token)
	if not doc or doc.status != "Expected":
		return {"ok": False, "message": _("This pass cannot be updated now.")}
	name = (data.get("agreement_name") or "").strip()
	if not name:
		return {"ok": False, "message": _("Type your name to accept the agreement.")}
	update = {}
	if data.get("id_number"):
		update.update(
			{"id_type": data.get("id_type") or "Other", "id_number": data.get("id_number").strip()[:40]}
		)
	if data.get("phone"):
		update["phone"] = data.get("phone").strip()[:40]
	if update:
		frappe.db.set_value("SG Visitor", doc.visitor, update)
	doc.db_set(
		{
			"agreement_name": name[:140],
			"agreement_accepted": 1,
			"vehicle_number": (data.get("vehicle_number") or "").strip()[:20] or doc.vehicle_number,
		}
	)
	return {"ok": True, "message": _("Thank you. Show your pass at reception.")}


def default_departure(arrival, hours: int = 2):
	return add_to_date(get_datetime(arrival), hours=hours)
