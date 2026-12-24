"""Tells partners what their drivers do at our stations, and what it costs.

A session is shown while it goes on. When it is over and its cost is known, the partner gets the
bill, which never changes: if the cost turns out to be another one, the bill is taken back by a
second one, and a third one says what is right.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.charging import ENDED_AT
from chargeweave.costs import pieces_of, work_out
from chargeweave.models import (
    ChargingSession,
    Organisation,
    PartnerPermission,
    PriceListVersion,
    RoamingObject,
    SessionCost,
)
from chargeweave.price_lists import CostLine
from chargeweave.prices import MARKET
from chargeweave.pricing import HOUR, PartKind, Prices, ratio
from chargeweave.roaming import shown

# How much a car has charged isn't news every few seconds.
EVERY = timedelta(minutes=1)


async def refresh_sessions(db: AsyncSession, organisation: Organisation) -> None:
    """The transaction has entered the organisation, and nobody else does this at the same time."""
    await _forget_deleted(db, organisation.id)
    found = await db.execute(
        select(ChargingSession, PartnerPermission, ENDED_AT)
        .join(PartnerPermission, PartnerPermission.id == ChargingSession.partner_permission_id)
        .where(
            PartnerPermission.organisation_id == organisation.id,
            ~PartnerPermission.settled,
            PartnerPermission.partner_id.is_not(None),
            ChargingSession.organisation_id == organisation.id,
            # Until then the car isn't plugged in.
            ChargingSession.evse.is_not(None),
        )
        .order_by(ChargingSession.id)
    )
    for session, given, ended_at in found.all():
        if ended_at is None:
            await _goes_on(db, session, given)
        elif not session.cost_due:  # soon it isn't, see costs.Biller
            await _is_over(db, organisation, session, given, ended_at)


async def _goes_on(db: AsyncSession, session: ChargingSession, given: PartnerPermission) -> None:
    known = await db.get(RoamingObject, (session.organisation_id, "session", session.id))
    if known and known.updated_at > datetime.now(UTC) - EVERY:
        return
    prices = await _prices(db, session)
    if prices:
        cost = await work_out(db, session, prices)
        price = _price(cost.currency, cost.total, cost.tax)
    else:
        price = _price("EUR", 0, 0)
    await _show(db, known, session, given, _session(session, given, None, price))


async def _is_over(
    db: AsyncSession,
    organisation: Organisation,
    session: ChargingSession,
    given: PartnerPermission,
    ended_at: datetime,
) -> None:
    known = await db.get(RoamingObject, (session.organisation_id, "session", session.id))
    cost = await db.scalar(
        select(SessionCost)
        .where(SessionCost.session_id == session.id)
        .order_by(SessionCost.id.desc())
        .limit(1)
    )
    # Without prices it is free, and nobody has told us in which currency.
    price = _price(cost.currency, cost.total, cost.tax) if cost else _price("EUR", 0, 0)
    described = _session(session, given, ended_at, price)
    await _show(db, known, session, given, described)
    given.settled = True

    last = await db.scalar(
        select(RoamingObject)
        .where(
            RoamingObject.organisation_id == session.organisation_id,
            RoamingObject.session_id == session.id,
        )
        .order_by(RoamingObject.id.desc())
        .limit(1)
    )
    if last and (cost is None or last.cost_id == cost.id):
        return
    if last:
        _add_bill(db, given, session.id, last.cost_id, shown.credit(last.id, last.body))
        # One after the other, so that partners get them in this order.
        await db.flush()
    prices = await _prices(db, session)
    amounts: dict[PartKind, int] = {}
    for line in cost.lines if cost else []:
        read = CostLine.model_validate(line)
        amounts[read.kind] = amounts.get(read.kind, 0) + read.amount
    ours = {"country_code": organisation.roaming_country, "party_id": organisation.roaming_party}
    assert session.evse is not None  # noqa: S101  # chosen above
    body = shown.bill(
        described,
        session.id,
        given.place,
        session.evse,
        ratio(max(ended_at - session.started_at, timedelta()), HOUR),
        prices,
        await _tariff(db, session, prices, ours),
        amounts,
        await pieces_of(db, session),
        MARKET,
    )
    _add_bill(db, given, session.id, cost.id if cost else None, {**ours, **body})
    await db.flush()


def _add_bill(
    db: AsyncSession,
    given: PartnerPermission,
    session_id: UUID,
    cost_id: UUID | None,
    body: dict[str, Any],
) -> None:
    db.add(
        RoamingObject(
            organisation_id=given.organisation_id,
            kind="cdr",
            id=uuid7(),
            partner_id=given.partner_id,
            session_id=session_id,
            cost_id=cost_id,
            body=body,
        )
    )


def _session(
    session: ChargingSession,
    given: PartnerPermission,
    ended_at: datetime | None,
    price: dict[str, Any],
) -> dict[str, Any]:
    driver: dict[str, Any] = {
        "cdr_token": {
            "country_code": given.country_code,
            "party_id": given.party_id,
            "uid": given.uid,
            "type": given.type,
            "contract_id": given.contract_id,
        },
        "auth_method": given.method,
    }
    if given.reference:
        driver["authorization_reference"] = given.reference
    assert session.evse is not None  # noqa: S101  # chosen above
    start_wh = session.meter_start_wh or Decimal()
    return shown.session(
        given.place,
        driver,
        (session.station_id, session.evse),
        session.connector,
        session.started_at,
        ended_at,
        max((session.meter_wh or start_wh) - start_wh, Decimal()) / 1000,
        price,
    )


def _price(currency: str, total: int, tax: int) -> dict[str, Any]:
    return {
        "currency": currency,
        "total_cost": {"excl_vat": (total - tax) / 100, "incl_vat": total / 100},
    }


async def _prices(db: AsyncSession, session: ChargingSession) -> Prices | None:
    if session.price_version_id is None:
        return None
    version = await db.get_one(PriceListVersion, session.price_version_id)
    return Prices.model_validate(version.prices)


async def _tariff(
    db: AsyncSession, session: ChargingSession, prices: Prices | None, ours: dict[str, Any]
) -> dict[str, Any] | None:
    """As it was on that day."""
    if prices is None or session.price_version_id is None:
        return None
    version = await db.get_one(PriceListVersion, session.price_version_id)
    day = session.started_at.astimezone(MARKET).date()
    return {
        **ours,
        "id": str(version.id),
        **shown.tariff(prices, version.valid_from, None, day),
        "last_updated": shown.moment(version.valid_from),
    }


async def _show(
    db: AsyncSession,
    known: RoamingObject | None,
    session: ChargingSession,
    given: PartnerPermission,
    body: dict[str, Any],
) -> None:
    if known is None:
        db.add(
            RoamingObject(
                organisation_id=session.organisation_id,
                kind="session",
                id=session.id,
                partner_id=given.partner_id,
                body=body,
            )
        )
    elif known.body != body:
        await db.execute(
            update(RoamingObject)
            .where(
                RoamingObject.organisation_id == session.organisation_id,
                RoamingObject.kind == "session",
                RoamingObject.id == session.id,
            )
            .values(body=body, updated_at=func.clock_timestamp())
        )
    await db.flush()


async def _forget_deleted(db: AsyncSession, organisation_id: UUID) -> None:
    """A station was deleted while a partner's driver charged there. Nobody is billed for that."""
    await db.execute(
        update(RoamingObject)
        .where(
            RoamingObject.organisation_id == organisation_id,
            RoamingObject.kind == "session",
            RoamingObject.body["status"].astext == "ACTIVE",
            ~exists().where(
                ChargingSession.organisation_id == organisation_id,
                ChargingSession.id == RoamingObject.id,
            ),
        )
        .values(
            body=RoamingObject.body.op("||")(func.jsonb_build_object("status", "INVALID")),
            updated_at=func.clock_timestamp(),
        )
        .execution_options(synchronize_session=False)
    )
