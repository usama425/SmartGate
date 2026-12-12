"""Watchlist screening with no Frappe imports."""

import re
from difflib import SequenceMatcher

TITLES = {"mr", "mrs", "ms", "miss", "dr", "prof", "sir", "mx"}


def norm_name(name: str | None) -> str:
	words = re.sub(r"[^\w\s]", " ", (name or "").lower()).split()
	return " ".join(sorted(w for w in words if w not in TITLES))


def norm_id(number: str | None) -> str:
	return re.sub(r"[^0-9A-Za-z]", "", number or "").upper()


def screen(person: dict, watchlist: list[dict], threshold: float = 0.88) -> list[dict]:
	"""Watchlist entries that match a person {name, id_number}: the same ID number, or a name at least
	`threshold` alike. Each hit carries a score (100 for an ID match) and why."""
	hits = []
	pid = norm_id(person.get("id_number"))
	pname = norm_name(person.get("name"))
	for entry in watchlist:
		eid = norm_id(entry.get("id_number"))
		if pid and eid and pid == eid:
			hits.append(dict(entry, score=100, why="same ID number"))
			continue
		ename = norm_name(entry.get("name"))
		if pname and ename:
			ratio = SequenceMatcher(None, pname, ename).ratio()
			if ratio >= threshold:
				hits.append(dict(entry, score=round(100 * ratio), why=f"name {round(100 * ratio)}% alike"))
	return sorted(hits, key=lambda h: -h["score"])
