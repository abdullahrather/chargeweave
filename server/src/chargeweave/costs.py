"""What a charging session costs: from its readings, by the prices that counted when it began.

While it goes on, the cost is worked out for whoever asks. When it is over, the result is written
down. A report that comes later has it worked out again, and then the new result comes beside the
old one. Nothing in here changes a result.
"""

import asyncio
import logging
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise, takewhile
from typing import cast
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.changes import announce
from chargeweave.charging import ENDED_AT
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.ledger import book
from chargeweave.models import (
    ChargingSession,
    MeterReading,
    PartnerPermission,
    PowerReason,
    PriceList,
    PriceListVersion,
    SessionCost,
)
from chargeweave.payments import settle
from chargeweave.price_lists import CostLine, CostOut, UsedAt, shown
from chargeweave.prices import MARKET
from chargeweave.pricing import Currency, Piece, Prices, cost
from chargeweave.problems import not_found, problems
from chargeweave.tenancy import InOrganisation, enter

log = logging.getLogger(__name__)

EVERY = 2.0
AT_ONCE = 100

# Whoever takes less isn't charging: no car charges with less than 1,380 W.
LEAST_WATTS = 100
# Meters count in steps, and cars need a moment to begin.
SHORT = timedelta(minutes=5)


def pieces(
    started_at: datetime,
    ended_at: datetime,
    readings: Sequence[tuple[datetime, Fraction]],
    whole: Fraction,
    held: Sequence[tuple[datetime, datetime]] = (),
) -> list[Piece]:
    """Cuts a session at its readings, which are in kilowatt-hours since the start and in order.

    The pieces have `whole` together, whatever the readings say. `held` is when the car was
    allowed nothing.
    """
    if ended_at <= started_at:
        return [Piece(started_at, started_at, whole)]
    points = [(started_at, Fraction())]
    for at, kwh in readings:
        if points[-1][0] < at < ended_at:
            points.append((at, min(max(kwh, points[-1][1]), whole)))
    points.append((ended_at, whole))
    found: list[Piece] = []
    for (begins, before), (ends, after) in pairwise(points):
        if (after - before) * 1000 * _HOUR >= LEAST_WATTS * _ticks(ends - begins):
            found.append(Piece(begins, ends, after - before))
        else:
            found += _standing(begins, ends, after - before, held)
    return _without_short(found)


def _standing(
    begins: datetime, ends: datetime, kwh: Fraction, held: Sequence[tuple[datetime, datetime]]
) -> list[Piece]:
    cuts = {at for span in held for at in span if begins < at < ends}
    edges = [begins, *sorted(cuts), ends]
    return [
        Piece(
            one,
            other,
            kwh * Fraction(_ticks(other - one), _ticks(ends - begins)),
            "waiting" if any(since <= one < until for since, until in held) else "idle",
        )
        for one, other in pairwise(edges)
    ]


def _without_short(found: list[Piece]) -> list[Piece]:
    """A short time without charging counts as charging, if the car charges after it."""
    result: list[Piece] = []
    idle: list[Piece] = []
    for piece in found:
        if piece.doing == "idle":
            idle.append(piece)
            continue
        if idle and piece.doing == "charging" and piece.begins - idle[0].begins < SHORT:
            idle = [Piece(one.begins, one.ends, one.kwh) for one in idle]
        result += [*idle, piece]
        idle = []
    return result + idle


def _ticks(length: timedelta) -> int:
    return length // timedelta(microseconds=1)


_HOUR = _ticks(timedelta(hours=1))


class ResultOut(CostOut):
    worked_out_at: datetime
    prices: Prices = Field(description="All the prices that counted, as they were then.")


class SessionCosts(BaseModel):
    price_list: UsedAt | None = Field(
        description="What counted at the station when the session began. Null if nothing did."
    )
    prices: Prices | None
    so_far: CostOut | None = Field(
        description="Up to the last report, while it goes on. Null once there are results, or "
        "without prices."
    )
    results: list[ResultOut] = Field(
        description="The newest first, and that one counts. There are several if the station "
        "reported something later."
    )


async def work_out(
    db: AsyncSession, session: ChargingSession, prices: Prices, *, ahead: timedelta | None = None
) -> CostOut:
    """With `ahead`, what it will cost by then if the car goes on as it does now."""
    found = await pieces_of(db, session, ahead)
    return shown(cost(prices, session.started_at, found, MARKET))


async def has_stopped(db: AsyncSession, session: ChargingSession) -> bool:
    """Whether the car has charged, and now takes nothing although it could: it is full."""
    found = await pieces_of(db, session)
    if not any(piece.doing == "charging" and piece.kwh > 0 for piece in found):
        return False
    idle = list(takewhile(lambda piece: piece.doing == "idle", reversed(found)))
    return bool(idle) and idle[0].ends - idle[-1].begins >= SHORT


async def pieces_of(
    db: AsyncSession, session: ChargingSession, ahead: timedelta | None = None
) -> list[Piece]:
    ended_at = await db.scalar(select(ENDED_AT).where(ChargingSession.id == session.id))
    start_wh = session.meter_start_wh or Decimal()
    whole_wh = max((session.meter_wh or start_wh) - start_wh, Decimal())
    readings = await db.execute(
        select(MeterReading.at, MeterReading.energy_wh)
        .where(MeterReading.session_id == session.id, MeterReading.energy_wh.is_not(None))
        .order_by(MeterReading.at)
    )
    until = ended_at or max(session.measured_at or session.started_at, session.started_at)
    found = pieces(
        session.started_at,
        until,
        [(at, Fraction(wh - start_wh) / 1000) for at, wh in readings if wh is not None],
        Fraction(whole_wh) / 1000,
        await _held(db, session.id, until),
    )
    if ahead is not None and ended_at is None:
        found.append(_going_on(session, until, max(datetime.now(UTC), until) + ahead, whole_wh))
    return found


def _going_on(
    session: ChargingSession, since: datetime, until: datetime, so_far_wh: Decimal
) -> Piece:
    watts = session.power_w
    if watts is None:  # the station doesn't say, so as much as on average
        hours = Decimal((since - session.started_at) / timedelta(hours=1))
        watts = so_far_wh / hours if hours else Decimal()
    kwh = Fraction(watts) / 1000 * Fraction(_ticks(until - since), _HOUR)
    return Piece(since, until, kwh, "charging" if watts >= LEAST_WATTS else "idle")


async def _held(
    db: AsyncSession, session_id: UUID, until: datetime
) -> list[tuple[datetime, datetime]]:
    """When load management let the car have nothing."""
    changes = (
        await db.execute(
            select(PowerReason.at, PowerReason.amps)
            .where(PowerReason.session_id == session_id)
            .order_by(PowerReason.at)
        )
    ).all()
    ends = [*(change.at for change in changes[1:]), until]
    return [(at, end) for (at, amps), end in zip(changes, ends, strict=False) if amps == 0]


class Biller:
    """Writes down what the sessions of all organisations cost, once they are over."""

    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions

    async def run(self) -> None:
        while True:
            try:
                more = await self.look()
            except UNREACHABLE as error:
                log.error("costs were not worked out, trying again: %r", error)
                more = False
            except Exception:  # whatever it was, the next ones must go on
                log.exception("costs were not worked out, trying again")
                more = False
            if not more:
                await asyncio.sleep(EVERY)

    async def look(self) -> bool:
        """Returns whether there may be more to do right now."""
        async with self._sessions() as db:
            due = (await db.execute(select("*").select_from(func.costs_due(AT_ONCE)))).all()
        done = 0
        for organisation_id, session_id in due:
            try:
                await self._bill(organisation_id, session_id)
                done += 1
            except UNREACHABLE:
                raise
            except Exception:  # one session must not stop the others
                log.exception("the cost of session %s was not worked out", session_id)
        return done == AT_ONCE

    async def _bill(self, organisation_id: UUID, session_id: UUID) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            # Locked, so that no report comes in between. Another server may be at it already.
            session = await db.scalar(
                select(ChargingSession)
                .where(ChargingSession.id == session_id, ChargingSession.cost_due)
                .with_for_update(skip_locked=True)
            )
            if session is None:
                return
            session.cost_due = False
            if session.ended_at is None and not session.abandoned:
                return
            if session.price_version_id is None:
                await settle(db, session_id)
                return
            version = await db.get_one(PriceListVersion, session.price_version_id)
            found = await work_out(db, session, Prices.model_validate(version.prices))
            lines = [line.model_dump(mode="json") for line in found.lines]
            last = await db.scalar(
                select(SessionCost)
                .where(SessionCost.session_id == session_id)
                .order_by(SessionCost.id.desc())
                .limit(1)
            )
            start_wh = session.meter_start_wh or Decimal()
            kwh = max((session.meter_wh or start_wh) - start_wh, Decimal()) / 1000
            known = last and (last.price_version_id, last.lines, last.kwh)
            if last is None or known != (version.id, lines, kwh):
                last = SessionCost(
                    organisation_id=organisation_id,
                    session_id=session_id,
                    price_version_id=version.id,
                    currency=found.currency,
                    total=found.total,
                    tax=found.tax,
                    lines=lines,
                    kwh=kwh,
                )
                db.add(last)
                await db.flush()
                if session.partner_permission_id:
                    # The partner has to get this one.
                    await db.execute(
                        update(PartnerPermission)
                        .where(PartnerPermission.id == session.partner_permission_id)
                        .values(settled=False)
                    )
            await book(db, session, last)
            await settle(db, session_id)
            await announce(db, [(organisation_id, session.station_id)])


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Charging"])


@router.get(
    "/charging-sessions/{session_id}/costs",
    operation_id="getSessionCosts",
    summary="What a charging session costs, and how that comes about",
    responses=problems(401, 404, 422),
)
async def get_session_costs(tenant: InOrganisation, session_id: UUID) -> SessionCosts:
    async with tenant.may("business.see") as db:
        session = await db.scalar(
            select(ChargingSession).where(
                ChargingSession.organisation_id == tenant.id, ChargingSession.id == session_id
            )
        )
        if session is None:
            raise not_found()
        if session.price_version_id is None:
            return SessionCosts(price_list=None, prices=None, so_far=None, results=[])
        found = await db.execute(
            select(PriceListVersion, PriceList)
            .join(PriceList, PriceList.id == PriceListVersion.price_list_id)
            .where(PriceListVersion.id == session.price_version_id)
        )
        version, price_list = found.one()
        prices = Prices.model_validate(version.prices)
        results = [
            ResultOut(
                worked_out_at=result.worked_out_at,
                prices=Prices.model_validate(then),
                currency=cast(Currency, result.currency),
                total=result.total,
                tax=result.tax,
                lines=[CostLine.model_validate(line) for line in result.lines],
            )
            for result, then in await db.execute(
                select(SessionCost, PriceListVersion.prices)
                .join(PriceListVersion, PriceListVersion.id == SessionCost.price_version_id)
                .where(
                    SessionCost.organisation_id == tenant.id,
                    SessionCost.session_id == session_id,
                )
                .order_by(SessionCost.id.desc())
            )
        ]
        return SessionCosts(
            price_list=UsedAt(id=price_list.id, name=price_list.name),
            prices=prices,
            so_far=None if results else await work_out(db, session, prices),
            results=results,
        )
