"""Keeps organisations apart.

Every transaction says who is asking and for which organisation. PostgreSQL's row-level security
then shows and accepts only rows of that organisation, so a query that forgets to filter returns
nothing of the others.
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Iterable
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends
from sqlalchemy import ColumnElement, func, or_, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from chargeweave.accounts import Asking, Me, RequireCaller
from chargeweave.database import Database, Sessions
from chargeweave.models import AuditEntry, Membership, Organisation, OwnRole
from chargeweave.permissions import ROLES, Permission, Permissions, permissions_of
from chargeweave.problems import Problem, not_found

log = logging.getLogger(__name__)

type Action = Literal[
    "organisation.created",
    "organisation.renamed",
    "member.invited",
    "member.joined",
    "member.role_changed",
    "member.removed",
    "member.left",
    "member.deleted_account",
    "invitation.revoked",
    "domain.added",
    "domain.proven",
    "domain.deleted",
    "sso.changed",
    "sso.removed",
    "sso.required",
    "sso.optional",
    "directory.on",
    "directory.off",
    "directory.added",
    "directory.role_changed",
    "directory.removed",
    "role.added",
    "role.renamed",
    "role.changed",
    "role.deleted",
    "key.added",
    "key.deleted",
    "plug_and_charge.turned_on",
    "plug_and_charge.turned_off",
    "contract.added",
    "contract.renewed",
    "webhook.added",
    "webhook.changed",
    "webhook.paused",
    "webhook.went_on",
    "webhook.given_up",
    "webhook.deleted",
    "site.created",
    "site.changed",
    "site.deleted",
    "site.arranged",
    "site.shared",
    "site.unshared",
    "stay.changed",
    "stay.removed",
    "tariff.changed",
    "guests.allowed",
    "guests.refused",
    "invoices.changed",
    "branding.changed",
    "assistant.turned_on",
    "assistant.turned_off",
    "agreement.changed",
    "agreement.removed",
    "station.created",
    "station.renamed",
    "station.outlet_changed",
    "station.password_replaced",
    "station.deleted",
    "station.commanded",
    "station.wired",
    "station.unwired",
    "circuit.added",
    "circuit.changed",
    "circuit.deleted",
    "building.changed",
    "building.removed",
    "building.key_replaced",
    "battery.changed",
    "battery.removed",
    "battery.key_replaced",
    "stations.commanded",
    "firmware.started",
    "firmware.paused",
    "firmware.went_on",
    "firmware.stopped",
    "card.added",
    "card.changed",
    "card.blocked",
    "card.unblocked",
    "card.deleted",
    "vehicle.added",
    "vehicle.changed",
    "vehicle.deleted",
    "timetable.changed",
    "timetable.removed",
    "checklist.added",
    "checklist.changed",
    "checklist.deleted",
    "part.added",
    "part.changed",
    "part.deleted",
    "part_place.added",
    "part_place.changed",
    "part_place.deleted",
    "price_list.added",
    "price_list.renamed",
    "price_list.deleted",
    "price_list.usual",
    "price_list.chosen",
    "price_list.unchosen",
    "prices.changed",
    "prices.withdrawn",
    "unknown_cards.accepted",
    "unknown_cards.refused",
    "drivers.forgotten",
    "drivers.kept",
    "alarms.changed",
    "settings.changed",
    "settings.set_back",
    "maintenance.planned",
    "maintenance.ended",
    "maintenance.called_off",
    "roaming.changed",
    "partner.invited",
    "partner.connected",
    "partner.ended",
    "partner.accepted",
    "partner.left",
    "partner.deleted",
    "partner.start_asked",
    "partner.stop_asked",
]


async def _set(db: AsyncSession, name: str, value: str) -> None:
    # Until the end of the transaction, so it can't leak to the next user of the connection.
    await db.execute(select(func.set_config(f"chargeweave.{name}", value, True)))


async def ask_as(db: AsyncSession, user_id: UUID) -> None:
    await _set(db, "user_id", str(user_id))


async def enter(db: AsyncSession, organisation_id: UUID) -> None:
    """Makes the rows of the organisation visible. Check first that the person may see them."""
    await _set(db, "organisation_id", str(organisation_id))


async def show_invitation(db: AsyncSession, token_hash: bytes) -> None:
    await _set(db, "invitation", token_hash.hex())


async def alone_in(db: AsyncSession, organisation_id: UUID) -> None:
    """Until the end of the transaction, no other that asks for this goes on."""
    key = func.hashtextextended(str(organisation_id), 0)
    await db.execute(select(func.pg_advisory_xact_lock(key)))


def needs_sso(organisation_id: UUID, asking: Asking, role: str, *, required: bool) -> bool:
    """Owners can always get in with their password, or a provider that fails would shut everybody
    out."""
    return required and role != "owner" and asking.sso_organisation_id != organisation_id


class Tenant:
    """The organisation in the address of a request, and who is asking."""

    def __init__(self, organisation_id: UUID, asking: Asking, sessions: Sessions) -> None:
        self.id = organisation_id
        self.user = asking.user
        self.is_key = not isinstance(asking.user, Me)
        self._asking = asking
        # Known in a transaction.
        self.role = ""
        self.own_role: OwnRole | None = None
        self.permissions: Permissions = frozenset()
        self._sessions = sessions

    @contextlib.asynccontextmanager
    async def as_anyone(self, *, alone: bool = False) -> AsyncIterator[AsyncSession]:
        """A transaction in the organisation, for everyone who belongs to it. 404 for the others.

        With `alone`, one at a time per organisation: two owners who remove each other or leave at
        once must not leave it without one.
        """
        async with self._sessions.begin() as db:
            if alone:
                await alone_in(db, self.id)
            await self._enter(db)
            yield db

    @contextlib.asynccontextmanager
    async def may(
        self, *permissions: Permission, alone: bool = False
    ) -> AsyncIterator[AsyncSession]:
        """The same for those with the permission, or one of them. 403 for the others."""
        async with self.as_anyone(alone=alone) as db:
            if self.permissions.isdisjoint(permissions):
                raise Problem(
                    403, "forbidden", f"This needs the permission {' or '.join(permissions)}."
                )
            yield db

    def must_have(self, permissions: Iterable[Permission], *, role: str = "own") -> None:
        """Nobody gives out or takes away more than they have. Only owners are above owners."""
        if (role == "owner" and self.role != "owner") or not self.permissions.issuperset(
            permissions
        ):
            raise Problem(403, "more_than_yours", "This needs permissions that you don't have.")

    async def _enter(self, db: AsyncSession) -> None:
        await ask_as(db, self.user.id)
        found = (
            await db.execute(
                select(Membership.role, OwnRole, Organisation.sso_required)
                .join(Organisation, Organisation.id == Membership.organisation_id)
                .outerjoin(OwnRole, OwnRole.id == Membership.own_role_id)
                .where(Membership.organisation_id == self.id, Membership.user_id == self.user.id)
            )
        ).one_or_none()
        if found is None:
            raise not_found()
        await enter(db, self.id)
        self.role, self.own_role, required = found
        if not self.is_key and needs_sso(self.id, self._asking, self.role, required=required):
            raise Problem(403, "sso_required", "Sign in with the organisation's single sign-on.")
        self.permissions = permissions_of(
            self.role, self.own_role.permissions if self.own_role else None, is_key=self.is_key
        )

    def record(self, db: AsyncSession, action: Action, **details: str) -> None:
        record(db, self.id, self.user.id, action, **details)


def having(permission: Permission) -> ColumnElement[bool]:
    """Of memberships: those with the permission."""
    return or_(
        Membership.role.in_([role for role, all_of in ROLES.items() if permission in all_of]),
        Membership.own_role_id.in_(
            select(OwnRole.id).where(OwnRole.permissions.contains([permission]))
        ),
    )


def _tenant(organisation_id: UUID, caller: RequireCaller, sessions: Database) -> Tenant:
    return Tenant(organisation_id, caller, sessions)


InOrganisation = Annotated[Tenant, Depends(_tenant)]


def record(
    db: AsyncSession, organisation_id: UUID, actor_id: UUID | None, action: Action, **details: str
) -> None:
    """Adds to the audit log, in the same transaction as the change itself.

    Without a person if it was a roaming partner or the server itself.
    """
    db.add(
        AuditEntry(
            organisation_id=organisation_id, actor_id=actor_id, action=action, details=details
        )
    )


async def check_isolation(engine: AsyncEngine) -> None:
    """Refuses to start with a database role that row-level security doesn't apply to."""
    try:
        async with asyncio.timeout(2), engine.connect() as connection:
            active = await connection.scalar(text("SELECT row_security_active('memberships')"))
    except (OperationalError, TimeoutError) as error:
        log.error("database unreachable at the start: %r", error)
        return
    if not active:
        raise RuntimeError(
            "DATABASE_URL connects as a role that can bypass row-level security. "
            "Use chargeweave_app."
        )
