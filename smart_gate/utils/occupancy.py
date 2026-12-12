"""Who is on site, peaks and overstays, with no Frappe imports."""

from datetime import datetime, timedelta


def on_site(events: list[dict]) -> set:
	"""People still inside from time-ordered [{"person", "direction": "In"|"Out"}] events."""
	inside = set()
	for ev in sorted(events, key=lambda e: e["time"]):
		if ev["direction"] == "In":
			inside.add(ev["person"])
		else:
			inside.discard(ev["person"])
	return inside


def peak(intervals: list[tuple], start: datetime, end: datetime, step_minutes: int = 60) -> list[tuple]:
	"""[(slot start, people inside at any moment of the slot)] for (in, out or None) intervals."""
	out = []
	slot = start
	step = timedelta(minutes=step_minutes)
	while slot < end:
		slot_end = slot + step
		count = sum(1 for i, o in intervals if i < slot_end and (o is None or o > slot))
		out.append((slot, count))
		slot = slot_end
	return out


def overstay_minutes(expected_departure: datetime | None, now: datetime, checked_out: bool = False) -> int:
	if checked_out or not expected_departure or now <= expected_departure:
		return 0
	return int((now - expected_departure).total_seconds() // 60)


def capacity_left(capacity: int, inside: int) -> int | None:
	return None if not capacity else capacity - inside
