"""Alarms: what is wrong at the stations, and who takes care of it.

Nothing raises an alarm at the moment something happens. Instead, the server looks at all stations
again and again, and compares what is wrong with the alarms that are open. So a restart or a lost
message can't hide anything, and an alarm closes by itself once its cause is gone.
"""

import asyncio
import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import Row, Select, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave import emails
from chargeweave.changes import announce
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.inventory import SILENCE
from chargeweave.mail import Mailer
from chargeweave.models import Alarm, Membership, Organisation, OwnRole, Site, Station, Ticket, User
from chargeweave.permissions import Permission, Permissions, permissions_of
from chargeweave.problems import Problem, not_found, problems
from chargeweave.readiness import at_risk
from chargeweave.tenancy import InOrganisation, Tenant, enter, having

log = logging.getLogger(__name__)

EVERY = 15.0
MAILS_AT_ONCE = 10
# Organisations. Pages need database connections too.
LOOKS_AT_ONCE = 4

type Kind = Literal["offline", "fault", "unused", "at_risk"]

# Compares what is wrong now with the open alarms of the organisation that was entered. Returns a
# station for each alarm that changed, for the pages that show it.
_COMPARE = text("""
    WITH rules AS (
        SELECT make_interval(mins => alarm_offline_minutes) AS offline,
            make_interval(mins => alarm_fault_minutes) AS fault,
            make_interval(days => alarm_unused_days) AS unused
        FROM organisations WHERE id = :organisation
    ), seen AS (
        SELECT id, site_id, last_seen_at, created_at, status, status_since, error,
            connection_id IS NULL OR last_seen_at <= now() - :silence AS offline
        FROM stations WHERE organisation_id = :organisation AND last_seen_at IS NOT NULL
    ), dark AS (
        -- Something at the site, such as its internet connection: one alarm, not one for each.
        SELECT site_id, max(last_seen_at) AS since FROM seen
        GROUP BY site_id
        HAVING count(*) > 1 AND bool_and(offline)
            AND min(last_seen_at) <= now() - (SELECT offline FROM rules)
    ), faults AS (
        SELECT id, site_id, status_since AS since, error FROM seen WHERE status = 'faulted'
        UNION ALL
        SELECT seen.id, site_id, updated_at, connectors.error
        FROM seen JOIN connectors ON station_id = seen.id AND connectors.status = 'faulted'
    ), wrong AS (
        SELECT 'offline' AS kind, site_id, CAST(NULL AS uuid) AS station_id,
            CAST(NULL AS text) AS detail, since
        FROM dark
        UNION ALL
        SELECT 'offline', site_id, id, NULL, last_seen_at FROM seen
        WHERE offline AND last_seen_at <= now() - (SELECT offline FROM rules)
            AND site_id NOT IN (SELECT site_id FROM dark)
        UNION ALL
        SELECT 'fault', site_id, id, string_agg(DISTINCT error, ', '), min(since) FROM faults
        GROUP BY site_id, id HAVING min(since) <= now() - (SELECT fault FROM rules)
        UNION ALL
        SELECT 'unused', site_id, id, NULL, since FROM seen
        CROSS JOIN LATERAL (
            SELECT greatest(seen.created_at, max(coalesce(ended_at, now()))) AS since
            FROM charging_sessions WHERE station_id = seen.id
        ) AS used
        WHERE NOT offline AND since <= now() - (SELECT unused FROM rules)
        UNION ALL
        SELECT DISTINCT ON (station_id) 'at_risk', site_id, station_id, detail, now()
        FROM jsonb_to_recordset(CAST(:at_risk AS jsonb))
            AS late (site_id uuid, station_id uuid, detail text)
    ), closed AS (
        UPDATE alarms SET closed_at = now()
        WHERE organisation_id = :organisation AND closed_at IS NULL AND NOT EXISTS (
            SELECT FROM wrong WHERE wrong.kind = alarms.kind AND wrong.site_id = alarms.site_id
                AND wrong.station_id IS NOT DISTINCT FROM alarms.station_id
        )
        RETURNING site_id, station_id
    ), raised AS (
        INSERT INTO alarms (organisation_id, kind, site_id, station_id, detail, since)
        SELECT :organisation, kind, site_id, station_id, detail, since FROM wrong
        ON CONFLICT (organisation_id, kind, site_id, station_id) WHERE closed_at IS NULL
        DO UPDATE SET detail = excluded.detail
            WHERE alarms.detail IS DISTINCT FROM excluded.detail
        RETURNING site_id, station_id
    )
    SELECT coalesce(station_id,
        (SELECT id FROM stations WHERE stations.site_id = changed.site_id LIMIT 1))
    FROM (SELECT * FROM closed UNION SELECT * FROM raised) AS changed
""")


@dataclass(frozen=True)
class Letter:
    """Alarms that nobody has taken, and who is told."""

    organisation_id: UUID
    organisation: str
    alarms: Sequence[Row[Alarm, str, str]]
    people: Sequence[Row[User, str, list[Permission] | None]]  # with their roles


class Watch:
    """Keeps the alarms of all organisations up to date, and emails those nobody takes."""

    def __init__(self, sessions: Sessions, mailer: Mailer, web_url: str) -> None:
        self._sessions = sessions
        self._mailer = mailer
        self._web_url = web_url.rstrip("/")

    async def run(self) -> None:
        while True:
            try:
                await self.look()
            except UNREACHABLE as error:
                log.error("alarms were not checked, trying again: %r", error)
            except Exception:  # whatever it was, alarms must go on
                log.exception("alarms were not checked, trying again")
            await asyncio.sleep(EVERY)

    async def look(self) -> None:
        letters: list[Letter] = []
        reachable = True
        side_by_side = asyncio.Semaphore(LOOKS_AT_ONCE)

        async def look_at(organisation_id: UUID) -> None:
            nonlocal reachable
            async with side_by_side:
                if not reachable:
                    return
                try:
                    if letter := await self._look_at(organisation_id):
                        letters.append(letter)
                except UNREACHABLE as error:
                    # The letters so far are marked as sent, so they have to go out.
                    log.error("not all alarms were checked: %r", error)
                    reachable = False
                except Exception:  # one organisation must not stop the others
                    log.exception("the alarms of %s were not checked", organisation_id)

        await asyncio.gather(*map(look_at, await _organisations(self._sessions)))
        # Side by side, so that a slow mail server holds up the next look less.
        few = asyncio.Semaphore(MAILS_AT_ONCE)
        await asyncio.gather(*(self._send(letter, few) for letter in letters))

    async def _look_at(self, organisation_id: UUID) -> Letter | None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            # Several servers may look, but not at the same organisation at once.
            key = func.hashtextextended(f"alarms {organisation_id}", 0)
            if not await db.scalar(select(func.pg_try_advisory_xact_lock(key))):
                return None
            minutes = (await db.get_one(Organisation, organisation_id)).alarm_at_risk_minutes
            late = [] if minutes is None else await at_risk(db, organisation_id, minutes)
            changed = await db.scalars(
                _COMPARE,
                {
                    "organisation": organisation_id,
                    "silence": SILENCE,
                    "at_risk": json.dumps(late),
                },
            )
            await announce(db, {(organisation_id, station) for station in changed if station})
            return await _letter(db, organisation_id)

    async def _send(self, letter: Letter, few: asyncio.Semaphore) -> None:
        async def tell(person: User, role: str, own: list[Permission] | None) -> bool:
            permissions = permissions_of(role, own)
            mail = emails.alarms(
                person,
                letter.organisation,
                [
                    (
                        alarm.kind,
                        f"{detail} ({station})"
                        if alarm.kind == "at_risk" and (detail := detail_for(permissions, alarm))
                        else station or site,
                    )
                    for alarm, site, station in letter.alarms
                ],
                f"{self._web_url}/{person.locale}/organisations/{letter.organisation_id}/alarms",
            )
            try:
                async with few:
                    await self._mailer.send(mail)
            except Exception:  # an email that can't be sent must not stop the others
                log.exception("an email about alarms was not sent")
                return False
            return True

        told = await asyncio.gather(*(tell(*person) for person in letter.people))
        if told and not any(told):
            # Nobody knows yet, so the next look tries again.
            async with self._sessions.begin() as db:
                await enter(db, letter.organisation_id)
                await db.execute(
                    update(Alarm)
                    .where(Alarm.id.in_([alarm.id for alarm, _, _ in letter.alarms]))
                    .values(emailed_at=None)
                )


async def _organisations(sessions: Sessions) -> list[UUID]:
    async with sessions.begin() as db:
        return list(await db.scalars(select(func.organisations_to_watch())))


async def _letter(db: AsyncSession, organisation_id: UUID) -> Letter | None:
    """The alarms that are due to be emailed, marked as such."""
    organisation = await db.get_one(Organisation, organisation_id)
    if organisation.alarm_email_minutes is None:
        return None
    wait = func.make_interval(0, 0, 0, 0, 0, organisation.alarm_email_minutes)
    due = (
        await db.execute(
            _named()
            .where(
                Alarm.organisation_id == organisation_id,
                Alarm.closed_at.is_(None),
                Alarm.taken_at.is_(None),
                Alarm.emailed_at.is_(None),
                Alarm.raised_at <= func.now() - wait,
            )
            .order_by(Alarm.id)
        )
    ).all()
    if not due:
        return None
    await db.execute(
        update(Alarm).where(Alarm.id.in_([row[0].id for row in due])).values(emailed_at=func.now())
    )
    people = await db.execute(
        select(User, Membership.role, OwnRole.permissions)
        .join(Membership, Membership.user_id == User.id)
        .outerjoin(OwnRole, OwnRole.id == Membership.own_role_id)
        .where(
            Membership.organisation_id == organisation_id,
            having("tickets.work"),
            Membership.alarm_emails,
        )
        .order_by(User.id)
    )
    return Letter(organisation_id, organisation.name, due, people.all())


def _named() -> Select[Alarm, str, str]:
    """Alarms with the names of their site and station."""
    return (
        select(Alarm, Site.name, Station.name)
        .join(Site, Site.id == Alarm.site_id)
        .outerjoin(Station, Station.id == Alarm.station_id)
    )


class AlarmOut(BaseModel):
    id: UUID
    kind: Kind = Field(
        description="Not connected, faulty, connected but without a charging session for days, or"
        " a vehicle there won't have enough when it leaves."
    )
    site_id: UUID
    site: str
    station_id: UUID | None = Field(description="Null if the whole site isn't connected.")
    station: str | None
    detail: str | None = Field(
        description="What the station calls the fault, or the name of the vehicle, which "
        "technicians don't see."
    )
    since: datetime = Field(description="How long it has been like this.")
    raised_at: datetime
    closed_at: datetime | None = Field(description="When it was over.")
    taken_at: datetime | None
    taken_by: str | None = Field(description="Who takes care of it.")
    ticket_id: UUID | None = Field(description="The ticket that was made for it, if there is one.")
    ticket_number: int | None


def detail_for(permissions: Permissions, alarm: Alarm) -> str | None:
    """Not everyone sees the vehicles."""
    hidden = alarm.kind == "at_risk" and "business.see" not in permissions
    return None if hidden else alarm.detail


class AlarmCount(BaseModel):
    open: int
    waiting: int = Field(description="Open, and nobody has taken them.")


Minutes = Annotated[int, Field(ge=0, le=7 * 24 * 60)]


class AlarmRules(BaseModel):
    """Null means never, and zero minutes at once."""

    offline_minutes: Minutes | None = Field(description="Raise one after this long offline.")
    fault_minutes: Minutes | None = Field(description="Raise one after this long faulty.")
    unused_days: Annotated[int, Field(ge=1, le=365)] | None = Field(
        description="Raise one if a connected station has had no session for this long."
    )
    at_risk_minutes: Minutes | None = Field(
        description="Raise one this long before a vehicle leaves without enough."
    )
    email_minutes: Minutes | None = Field(
        description="Email owners and operators about an alarm nobody has taken for this long."
    )


class AlarmSettings(AlarmRules):
    email_me: bool = Field(description="Whether the person asking wants these emails.")


class EmailMe(BaseModel):
    email_me: bool


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Alarms"])


@router.get(
    "/alarms",
    operation_id="listAlarms",
    summary="Alarms, newest first",
    responses=problems(401, 404, 422),
)
async def list_alarms(
    tenant: InOrganisation,
    is_open: Annotated[bool | None, Query(alias="open")] = None,
    station_id: Annotated[
        UUID | None, Query(description="Only those of one station, without those of its site.")
    ] = None,
    before: Annotated[
        UUID | None, Query(description="The last alarm of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[AlarmOut]:
    query = _told().where(Alarm.organisation_id == tenant.id).order_by(Alarm.id.desc()).limit(limit)
    if is_open is not None:
        query = query.where(Alarm.closed_at.is_(None) == is_open)
    if station_id:
        query = query.where(Alarm.station_id == station_id)
    if before:
        query = query.where(Alarm.id < before)
    async with tenant.as_anyone() as db:
        return [_out(tenant, row) for row in await db.execute(query)]


def _told() -> Select[Any]:
    """Alarms with all that is said about them."""
    return (
        _named()
        .add_columns(User.name, Ticket.id, Ticket.number)
        .outerjoin(User, User.id == Alarm.taken_by)
        .outerjoin(
            Ticket,
            (Ticket.organisation_id == Alarm.organisation_id) & (Ticket.alarm_id == Alarm.id),
        )
    )


def _out(tenant: Tenant, row: Sequence[Any]) -> AlarmOut:
    alarm, site, station, person, ticket_id, number = row
    return AlarmOut.model_validate(
        {
            **{name: getattr(alarm, name, None) for name in AlarmOut.model_fields},
            "detail": detail_for(tenant.permissions, alarm),
            "site": site,
            "station": station,
            "taken_by": person,
            "ticket_id": ticket_id,
            "ticket_number": number,
        }
    )


@router.get(
    "/alarms/count",
    operation_id="countAlarms",
    summary="How many alarms are open",
    responses=problems(401, 404, 422),
)
async def count_alarms(tenant: InOrganisation) -> AlarmCount:
    async with tenant.as_anyone() as db:
        row = (
            await db.execute(
                select(
                    func.count().label("open"),
                    func.count().filter(Alarm.taken_at.is_(None)).label("waiting"),
                ).where(Alarm.organisation_id == tenant.id, Alarm.closed_at.is_(None))
            )
        ).one()
        return AlarmCount.model_validate(row, from_attributes=True)


@router.get(
    "/alarms/{alarm_id}",
    operation_id="getAlarm",
    summary="One alarm",
    responses=problems(401, 404, 422),
)
async def get_alarm(tenant: InOrganisation, alarm_id: UUID) -> AlarmOut:
    query = _told().where(Alarm.organisation_id == tenant.id, Alarm.id == alarm_id)
    async with tenant.as_anyone() as db:
        row = (await db.execute(query)).one_or_none()
        if row is None:
            raise not_found()
        return _out(tenant, row)


@router.post(
    "/alarms/{alarm_id}/take",
    status_code=204,
    operation_id="takeAlarm",
    summary="Take care of an alarm (everyone but viewers)",
    description="Then it isn't emailed any more. The first to take it has it.",
    responses=problems(401, 403, 404, 422),
)
async def take_alarm(tenant: InOrganisation, alarm_id: UUID) -> None:
    async with tenant.may("tickets.work") as db:
        await take(db, tenant, await find_alarm(db, tenant.id, alarm_id))


async def find_alarm(db: AsyncSession, organisation_id: UUID, alarm_id: UUID) -> Alarm:
    """It stays as it is until the end of the transaction."""
    alarm = await db.scalar(
        select(Alarm)
        .where(Alarm.organisation_id == organisation_id, Alarm.id == alarm_id)
        .with_for_update()
    )
    if alarm is None:
        raise not_found()
    return alarm


async def take(db: AsyncSession, tenant: Tenant, alarm: Alarm) -> None:
    if alarm.taken_at is None:
        alarm.taken_at, alarm.taken_by = func.now(), tenant.user.id
        await announce_at(db, tenant.id, alarm.site_id, alarm.station_id)


async def announce_at(
    db: AsyncSession, organisation_id: UUID, site_id: UUID, station_id: UUID | None
) -> None:
    """Pages listen for stations. Any of the site stands for the whole of it."""
    station = station_id or await db.scalar(
        select(Station.id).where(Station.site_id == site_id).limit(1)
    )
    if station:
        await announce(db, [(organisation_id, station)])


@router.get(
    "/alarm-settings",
    operation_id="getAlarmSettings",
    summary="When something becomes an alarm, and who is emailed",
    responses=problems(401, 404, 422),
)
async def get_alarm_settings(tenant: InOrganisation) -> AlarmSettings:
    async with tenant.as_anyone() as db:
        organisation = await db.get_one(Organisation, tenant.id)
        member = await db.get_one(Membership, (tenant.id, tenant.user.id))
        return AlarmSettings(
            **{name: getattr(organisation, f"alarm_{name}") for name in AlarmRules.model_fields},
            email_me=member.alarm_emails,
        )


@router.put(
    "/alarm-settings",
    status_code=204,
    operation_id="setAlarmRules",
    summary="Change when something becomes an alarm (owners)",
    responses=problems(401, 403, 404, 422),
)
async def set_alarm_rules(tenant: InOrganisation, body: AlarmRules) -> None:
    async with tenant.may("organisation.manage", alone=True) as db:
        organisation = await db.get_one(Organisation, tenant.id)
        for name, value in body.model_dump().items():
            setattr(organisation, f"alarm_{name}", value)
        if db.is_modified(organisation):
            tenant.record(db, "alarms.changed")


@router.put(
    "/alarm-emails",
    status_code=204,
    operation_id="emailMeAlarms",
    summary="Choose whether to get emails about alarms (everyone but viewers)",
    responses=problems(401, 403, 404, 422),
)
async def email_me_alarms(tenant: InOrganisation, body: EmailMe) -> None:
    async with tenant.may("tickets.work") as db:
        if tenant.is_key:
            raise Problem(403, "forbidden", "An API key gets no emails.")
        member = await db.get_one(Membership, (tenant.id, tenant.user.id))
        member.alarm_emails = body.email_me
