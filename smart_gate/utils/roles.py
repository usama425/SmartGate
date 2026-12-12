"""SmartGate roles and the checks every endpoint makes."""

import frappe
from frappe import _

MANAGER = "SG Manager"
RECEPTION = "SG Receptionist"
HOST = "SG Host"
FACILITIES = "SG Facilities"
STAFF = (MANAGER, RECEPTION, FACILITIES)

# (role, desk access)
ROLES = [(MANAGER, 1), (RECEPTION, 1), (HOST, 1), (FACILITIES, 1)]


def roles(user: str | None = None) -> set[str]:
	return set(frappe.get_roles(user or frappe.session.user))


def has_any(*wanted, user: str | None = None) -> bool:
	mine = roles(user)
	return "System Manager" in mine or bool(mine & set(wanted))


def is_manager(user: str | None = None) -> bool:
	return has_any(MANAGER, user=user)


def is_front_desk(user: str | None = None) -> bool:
	return has_any(MANAGER, RECEPTION, user=user)


def require(*wanted) -> None:
	if not has_any(*wanted):
		frappe.throw(
			_("You need one of these roles: {0}.").format(", ".join(_(r) for r in wanted)),
			frappe.PermissionError,
		)


def require_front_desk() -> None:
	require(MANAGER, RECEPTION)


def require_facilities() -> None:
	require(MANAGER, FACILITIES)


def require_manager() -> None:
	require(MANAGER)


def has_app_permission() -> bool:
	return has_any(*STAFF, HOST)
