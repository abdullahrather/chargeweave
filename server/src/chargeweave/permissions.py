"""What people may do in an organisation, and which role may do what.

Whoever belongs to it sees its sites, stations, sessions, alarms and tickets. All else needs one
of these.
"""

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
    "members.manage",
    "audit.see",
]
type Permissions = frozenset[Permission]
type Role = Literal["owner", "operator", "technician", "viewer"]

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
    "members.manage",
    "audit.see",
}
ROLES: dict[str, Permissions] = {
    "owner": EVERYTHING,
    "operator": _OPERATOR,
    "technician": _TECHNICIAN,
    "viewer": _VIEWER,
}


def roles_with(permission: Permission) -> list[str]:
    return [role for role, permissions in ROLES.items() if permission in permissions]
