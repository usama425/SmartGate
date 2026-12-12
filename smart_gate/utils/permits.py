"""Contractor permits and inductions with no Frappe imports."""

from datetime import date, timedelta


def induction_valid(completed_on: date | None, valid_months: int, on: date) -> tuple[bool, date | None]:
	if not completed_on:
		return False, None
	expires = completed_on + timedelta(days=round(valid_months * 30.44)) if valid_months else None
	return (expires is None or on <= expires), expires


def permit_state(status: str, valid_from: date, valid_to: date, on: date) -> str:
	"""What a permit means on a day: Active only when approved and in its dates."""
	if status in ("Draft", "Requested", "Rejected", "Closed", "Suspended"):
		return status
	if on < valid_from:
		return "Approved"
	if on > valid_to:
		return "Expired"
	return "Active"


def checklist_complete(rows: list[dict]) -> list[str]:
	"""Mandatory checks not done."""
	return [r["check"] for r in rows if r.get("mandatory") and not r.get("done")]
