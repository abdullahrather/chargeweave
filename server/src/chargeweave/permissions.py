"""What people may do in an organisation, and which of the usual roles may do what.

Whoever belongs to it sees its sites, stations, sessions, alarms and tickets. All else needs one
of these.
"""

from collections.abc import Iterable
from typing import Literal

type Permission = Literal[
    "business.see",  # costs, prices, revenue, vehicles, and what cards do at partners' stations
    "tickets.work",  # alarms, tickets and spare parts
    "stations.operate",  # commands to a station, and its messages
    "network.manage",  # sites, stations, circuits, batteries, settings
    "firmware.manage",
    "fleet.manage",  # cards, vehicles, timetables, reservations
    "prices.manage",
    "upkeep.manage",  # checklists, the list of spare parts, planned maintenance
    "billing.manage",  # details on invoices, shares of site owners
    "partners.manage",
    "organisation.manage",
    "integrations.manage",  # API keys and webhooks
    "members.manage",
    "audit.see",
]
type Permissions = frozenset[Permission]
# Next to the four that every organisation has, it can make roles of its own.
type Role = Literal["owner", "operator", "technician", "viewer", "own"]

_VIEWER: Permissions = frozenset({"business.see"})
_TECHNICIAN: Permissions = frozenset({"tickets.work", "stations.operate"})
_OPERATOR: Permissions = (
    _VIEWER
    | _TECHNICIAN
    | {"network.manage", "firmware.manage", "fleet.manage", "prices.manage", "upkeep.manage"}
)
EVERYTHING: Permissions = _OPERATOR | {
    "billing.manage",
    "partners.manage",
    "organisation.manage",
    "integrations.manage",
    "members.manage",
    "audit.see",
}
ROLES: dict[str, Permissions] = {
    "owner": EVERYTHING,
    "operator": _OPERATOR,
    "technician": _TECHNICIAN,
    "viewer": _VIEWER,
}
# Whoever manages these has to see them.
_NEEDS_BUSINESS = frozenset({"billing.manage", "fleet.manage", "prices.manage"})


def with_needed(permissions: Iterable[Permission]) -> Permissions:
    chosen = frozenset(permissions)
    return chosen | {"business.see"} if chosen & _NEEDS_BUSINESS else chosen


# A key that got out must not be able to make others.
_NOT_FOR_KEYS: Permissions = frozenset({"integrations.manage", "members.manage"})


def permissions_of(
    role: str, own: Iterable[Permission] | None, *, is_key: bool = False
) -> Permissions:
    """`own` is what the organisation's own role allows, if it is one."""
    permissions = ROLES[role] if own is None else frozenset(own)
    return permissions - _NOT_FOR_KEYS if is_key else permissions
