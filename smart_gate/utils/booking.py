"""Booking maths with no Frappe imports: conflicts with buffers, free slots, recurrence, auto-release
and utilisation."""

from datetime import date, datetime, time, timedelta


def overlaps(
	a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime, buffer_minutes: int = 0
) -> bool:
	"""Two bookings clash when they overlap once each is padded by the buffer (cleaning, set-up)."""
	pad = timedelta(minutes=buffer_minutes or 0)
	return a_start < b_end + pad and b_start < a_end + pad


def conflicts(start: datetime, end: datetime, others: list[tuple], buffer_minutes: int = 0) -> list:
	"""others: [(name, start, end)] → names that clash."""
	return [name for name, s, e in others if overlaps(start, end, s, e, buffer_minutes)]


def check_rules(
	start: datetime,
	end: datetime,
	open_from: time | None,
	open_to: time | None,
	max_hours: float = 0,
	min_minutes: int = 15,
) -> list[str]:
	problems = []
	if end <= start:
		problems.append("The booking ends before it starts")
		return problems
	minutes = (end - start).total_seconds() / 60
	if minutes < min_minutes:
		problems.append(f"Bookings are at least {min_minutes} minutes")
	if max_hours and minutes > max_hours * 60 + 1e-9:
		problems.append(f"Bookings are at most {max_hours:g} hours")
	if open_from and open_to:
		if start.date() != end.date() or start.time() < open_from or end.time() > open_to:
			problems.append(f"The resource is bookable from {open_from:%H:%M} to {open_to:%H:%M}")
	return problems


def free_slots(
	day: date,
	open_from: time,
	open_to: time,
	busy: list[tuple],
	min_minutes: int = 30,
	buffer_minutes: int = 0,
) -> list[tuple]:
	"""Free [start, end) gaps in the open hours of a day around busy (start, end) periods, padded by the buffer."""
	cursor = datetime.combine(day, open_from)
	close = datetime.combine(day, open_to)
	pad = timedelta(minutes=buffer_minutes or 0)
	out = []
	for busy_start, busy_end in sorted(busy):
		s, e = max(busy_start - pad, cursor), busy_end + pad
		if s > cursor and (s - cursor).total_seconds() / 60 >= min_minutes:
			out.append((cursor, min(s, close)))
		cursor = max(cursor, e)
		if cursor >= close:
			break
	if cursor < close and (close - cursor).total_seconds() / 60 >= min_minutes:
		out.append((cursor, close))
	return out


def occurrences(
	start: datetime, end: datetime, rule: str, until: date, weekdays_only: bool = False, limit: int = 100
) -> list[tuple]:
	"""Repeats of a booking: Daily or Weekly, up to `until` (the first one included)."""
	step = {"Daily": timedelta(days=1), "Weekly": timedelta(weeks=1)}.get(rule)
	out = [(start, end)]
	if not step:
		return out
	s, e = start + step, end + step
	while s.date() <= until and len(out) < limit:
		if not (weekdays_only and s.weekday() >= 5):
			out.append((s, e))
		s, e = s + step, e + step
	return out


def release_due(start: datetime, checked_in: bool, now: datetime, grace_minutes: int) -> bool:
	"""An unclaimed booking is released (no-show) `grace_minutes` after it should have started."""
	return not checked_in and grace_minutes > 0 and now >= start + timedelta(minutes=grace_minutes)


def utilisation(booked: list[tuple], open_from: time, open_to: time, days: list[date]) -> float:
	"""Booked minutes inside opening hours as a share of the open minutes over the days."""
	open_minutes = 0.0
	used = 0.0
	for day in days:
		o, c = datetime.combine(day, open_from), datetime.combine(day, open_to)
		open_minutes += max(0.0, (c - o).total_seconds() / 60)
		for s, e in booked:
			lo, hi = max(s, o), min(e, c)
			if hi > lo:
				used += (hi - lo).total_seconds() / 60
	return round(100 * used / open_minutes, 1) if open_minutes else 0.0


def hours(start: datetime, end: datetime) -> float:
	return round((end - start).total_seconds() / 3600, 2)
