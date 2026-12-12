"""Visitor passes with no Frappe imports: signed QR payloads, badge codes and visit windows."""

import base64
import hashlib
import hmac
from datetime import datetime, timedelta

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I


def sign(visit: str, valid_until: datetime, secret: str) -> str:
	"""A compact QR payload 'SG1.<visit>.<expiry>.<mac>' that the reception desk can verify offline."""
	expiry = valid_until.strftime("%Y%m%d%H%M")
	body = f"SG1.{visit}.{expiry}"
	mac = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()[:9]
	return f"{body}.{base64.urlsafe_b64encode(mac).decode().rstrip('=')}"


def verify(payload: str, secret: str, now: datetime) -> tuple[str | None, str]:
	"""(visit name, problem) — the problem is '' when the pass is good."""
	parts = (payload or "").strip().split(".")
	if len(parts) < 4 or parts[0] != "SG1":
		return None, "not a SmartGate pass"
	visit, expiry, mac = ".".join(parts[1:-2]), parts[-2], parts[-1]
	try:
		valid_until = datetime.strptime(expiry, "%Y%m%d%H%M")
	except ValueError:
		return None, "damaged pass"
	expected = sign(visit, valid_until, secret).rsplit(".", 1)[1]
	if not hmac.compare_digest(expected, mac):
		return None, "the pass signature does not match"
	if now > valid_until:
		return visit, "the pass has expired"
	return visit, ""


def badge_code(seed: int, length: int = 6) -> str:
	"""A short code to type when a QR cannot be scanned (from a number, e.g. a hash of the visit)."""
	out = []
	n = abs(int(seed))
	for _i in range(length):
		n, r = divmod(n, len(ALPHABET))
		out.append(ALPHABET[r])
	return "".join(out)


def code_for(visit: str, secret: str) -> str:
	digest = hmac.new(secret.encode(), visit.encode(), hashlib.sha256).hexdigest()
	return badge_code(int(digest[:15], 16))


def window(
	expected_arrival: datetime,
	expected_departure: datetime | None,
	early_minutes: int = 60,
	grace_hours: int = 4,
) -> tuple[datetime, datetime]:
	"""When a pass works: from `early_minutes` before the arrival to `grace_hours` after the departure (or
	the end of the arrival day)."""
	start = expected_arrival - timedelta(minutes=early_minutes)
	if expected_departure:
		end = expected_departure + timedelta(hours=grace_hours)
	else:
		end = expected_arrival.replace(hour=23, minute=59, second=0, microsecond=0)
	return start, end


def mask_id(number: str | None, keep: int = 4) -> str:
	number = (number or "").strip()
	if len(number) <= keep:
		return number
	return "•" * (len(number) - keep) + number[-keep:]
