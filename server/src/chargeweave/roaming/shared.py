"""Keeps what partners are shown in step with the sites, stations and prices.

Each object is compared with what partners were shown last. Only a real difference gives it a new
time, so a partner that asks for what changed since yesterday gets that and nothing else.
"""

from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from itertools import batched, pairwise
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.inventory import is_online
from chargeweave.models import (
    Card,
    Connector,
    Organisation,
    PriceList,
    PriceListVersion,
    Reservation,
    RoamingObject,
    Site,
    Station,
)
from chargeweave.prices import MARKET
from chargeweave.pricing import Prices
from chargeweave.roaming import shown
from chargeweave.roaming.bills import refresh_sessions

AT_ONCE = 1000
ORDER = ("token", "tariff", "location", "evse")

IS_VALID = ~Card.blocked & (Card.expires_at.is_(None) | (Card.expires_at > func.now()))

type Key = tuple[str, UUID]
type Json = dict[str, Any]


async def refresh(db: AsyncSession, organisation_id: UUID) -> None:
    """To what is so now. The transaction has entered the organisation."""
    # One after the other, so that whoever has asked later doesn't see older times appear.
    name = f"roaming {organisation_id}"
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(name, 0))))
    organisation = await db.get_one(Organisation, organisation_id)
    await refresh_sessions(db, organisation)
    now = await _now(db, organisation)
    found = await db.execute(
        select(
            RoamingObject.kind,
            RoamingObject.id,
            RoamingObject.location_id,
            RoamingObject.body,
            RoamingObject.removed,
        ).where(
            RoamingObject.organisation_id == organisation_id, RoamingObject.partner_id.is_(None)
        )
    )
    changed = []
    for kind, id_, location_id, body, removed in found:
        new = now.pop((kind, id_), None)
        if new is None and not removed:
            changed.append((kind, id_, location_id, body, True))
        elif new is not None and (removed or new[1] != body):
            changed.append((kind, id_, *new, False))
    changed += [(*key, *new, False) for key, new in now.items()]
    # They are sent in this order: prices before the charging points that have them, and prices that
    # are gone after them.
    changed.sort(key=lambda one: 3 if one[0] == "tariff" and one[4] else ORDER.index(one[0]))
    columns = ("kind", "id", "location_id", "body", "removed")
    for part in batched(changed, AT_ONCE, strict=False):
        rows = [
            {"organisation_id": organisation_id, **dict(zip(columns, row, strict=True))}
            for row in part
        ]
        new_ones = insert(RoamingObject).values(rows)
        await db.execute(
            new_ones.on_conflict_do_update(
                index_elements=["organisation_id", "kind", "id"],
                set_={
                    "body": new_ones.excluded.body,
                    "removed": new_ones.excluded.removed,
                    "updated_at": func.clock_timestamp(),
                },
            )
        )


async def _now(
    db: AsyncSession, organisation: Organisation
) -> dict[Key, tuple[UUID | None, dict[str, Any]]]:
    objects: dict[Key, tuple[UUID | None, dict[str, Any]]] = {}
    organisation_id = organisation.id
    if organisation.roaming_party is None:
        return objects
    party = (organisation.roaming_country, organisation.roaming_party)
    for card_number, valid in await db.execute(
        select(Card.number, IS_VALID).where(
            Card.organisation_id == organisation_id, Card.at_partners
        )
    ):
        body = shown.card(organisation_id, party, organisation.name, card_number, valid=valid)
        objects["token", shown.card_id(organisation_id, card_number)] = (None, body)
    sites = {
        site.id: site
        for site in await db.scalars(
            select(Site).where(
                Site.organisation_id == organisation_id, Site.roaming_address.is_not(None)
            )
        )
        if site.latitude is not None and site.longitude is not None
    }
    stations = list(
        await db.scalars(
            select(Station).where(
                Station.organisation_id == organisation_id,
                Station.site_id.in_(sites),
                Station.plug.is_not(None),
            )
        )
    )
    connectors: dict[tuple[UUID, int], dict[int, str]] = defaultdict(dict)
    for station_id, evse, number, status in await db.execute(
        select(Connector.station_id, Connector.evse, Connector.connector, Connector.status)
        .where(Connector.organisation_id == organisation_id)
        .order_by(Connector.station_id, Connector.evse, Connector.connector)
    ):
        connectors[station_id, evse][number] = status
    reserved = {
        (station_id, evse)
        for station_id, evse in await db.execute(
            select(Reservation.station_id, Reservation.evse).where(
                Reservation.organisation_id == organisation_id,
                Reservation.ended_at.is_(None),
                Reservation.until > func.now(),
            )
        )
    }
    usual, versions = await _prices(db, organisation_id)
    by_id = {station.id: station for station in stations}

    for site in sites.values():
        address = shown.RoamingAddress.model_validate(site.roaming_address)
        assert site.latitude is not None  # noqa: S101  # chosen above
        assert site.longitude is not None  # noqa: S101
        body = shown.location(site.name, address, site.latitude, site.longitude, MARKET.key)
        objects["location", site.id] = (None, body)
    used: set[UUID] = set()
    for (station_id, evse), statuses in connectors.items():
        station = by_id.get(station_id)
        if station is None:
            continue
        assert station.plug is not None  # noqa: S101  # chosen above
        assert station.kilowatts is not None  # noqa: S101
        site = sites[station.site_id]
        price_list_id = station.price_list_id or site.price_list_id or usual
        if price_list_id:
            used.add(price_list_id)
        name = shown.station_number(
            organisation.roaming_country, organisation.roaming_party, station.guest_code
        )
        body = shown.evse(
            evse_id=f"{name}*{evse}",
            name=station.name,
            status=shown.status(
                online=is_online(station),
                reserved=(station_id, evse) in reserved,
                connectors=set(statuses.values()),
            ),
            connectors=list(statuses),
            plug=station.plug,
            kilowatts=station.kilowatts,
            tariffs=[version.id for version in versions.get(price_list_id, [])],
        )
        objects["evse", shown.evse_uid(station_id, site.id, evse)] = (site.id, body)
    now: datetime = await db.scalar(select(func.now()))  # type: ignore[assignment]
    today = now.astimezone(MARKET).date()
    for price_list_id in used:
        for version, following in pairwise([*versions.get(price_list_id, []), None]):
            assert version is not None  # noqa: S101  # only the last one is none
            until = following.valid_from if following else None
            prices = Prices.model_validate(version.prices)
            body = shown.tariff(prices, version.valid_from, until, today)
            objects["tariff", version.id] = (None, body)
    return objects


async def _prices(
    db: AsyncSession, organisation_id: UUID
) -> tuple[UUID | None, dict[UUID | None, list[PriceListVersion]]]:
    """The usual price list, and of each list the prices that count now or will later."""
    usual = await db.scalar(
        select(PriceList.id).where(PriceList.organisation_id == organisation_id, PriceList.usual)
    )
    versions: dict[UUID | None, list[PriceListVersion]] = defaultdict(list)
    later = PriceListVersion.valid_from > func.now()
    for version, is_later in await db.execute(
        select(PriceListVersion, later)
        .where(PriceListVersion.organisation_id == organisation_id)
        .order_by(PriceListVersion.valid_from)
    ):
        ones = versions[version.price_list_id]
        if not is_later:
            ones.clear()
        ones.append(version)
    return usual, versions


def card_of(one: RoamingObject, ours: Json) -> Json:
    """One of our cards. In OCPI none is ever gone, only not valid any more."""
    valid = one.body["valid"] and not one.removed
    return {**ours, **one.body, "valid": valid, "last_updated": shown.moment(one.updated_at)}


def plain(one: RoamingObject, ours: Json) -> Json:
    """`ours` is the country and the party, as in all objects. A bill keeps those that it had."""
    return {
        **ours,
        "id": str(one.id),
        **one.body,
        "last_updated": shown.moment(one.updated_at),
    }


async def locations_of(
    db: AsyncSession,
    found: Sequence[RoamingObject],
    ours: Json,
    *,
    gone_too: bool,
) -> list[Json]:
    """Whole ones, with their charging points and connectors."""
    points: dict[UUID | None, list[RoamingObject]] = defaultdict(list)
    query = (
        select(RoamingObject)
        .where(RoamingObject.location_id.in_([one.id for one in found]))
        .order_by(RoamingObject.created_at, RoamingObject.id)
    )
    for point in await db.scalars(query):
        points[point.location_id].append(point)
    return [
        {
            **ours,
            "id": str(one.id),
            **one.body,
            "evses": [evse_of(point) for point in points[one.id] if gone_too or not point.removed],
            "last_updated": shown.moment(
                max([one.updated_at, *(point.updated_at for point in points[one.id])])
            ),
        }
        for one in found
    ]


def evse_of(point: RoamingObject) -> Json:
    body = dict(point.body)
    if point.removed:
        # The number on the station may be at another location by now.
        body.pop("evse_id")
        body["status"] = "REMOVED"
    at = shown.moment(point.updated_at)
    connectors = [{**one, "last_updated": at} for one in body["connectors"]]
    return {"uid": str(point.id), **body, "connectors": connectors, "last_updated": at}
