"""Finds the stations that partners know, by the names they know them by."""

from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.models import Connector, Organisation, Site, Station
from chargeweave.prices import MARKET
from chargeweave.roaming import shown

# Of a station and its site. The others aren't shown, see shared.py.
IS_SHARED: ColumnElement[bool] = (
    Station.plug.is_not(None) & Site.roaming_address.is_not(None) & Site.latitude.is_not(None)
)


async def place_of(db: AsyncSession, station: Station) -> dict[str, Any]:
    """Where it is, to be kept for the bill. The station is shared."""
    site = await db.get_one(Site, station.site_id)
    organisation = await db.get_one(Organisation, station.organisation_id)
    address = shown.RoamingAddress.model_validate(site.roaming_address)
    assert site.latitude is not None  # noqa: S101  # see IS_SHARED
    assert site.longitude is not None  # noqa: S101
    assert station.plug is not None  # noqa: S101
    assert station.kilowatts is not None  # noqa: S101
    number = shown.station_number(
        organisation.roaming_country, organisation.roaming_party, station.guest_code
    )
    location = shown.location(site.name, address, site.latitude, site.longitude, MARKET.key)
    return shown.place(site.id, location, number, station.plug, station.kilowatts)


async def find_evse(
    db: AsyncSession, organisation_id: UUID, location_id: str, uid: str | None
) -> tuple[Station, int] | None:
    """A charging point. Without its name only if the location has no other."""
    try:
        site_id = UUID(location_id)
    except ValueError:
        return None
    found = [
        (station, evse)
        for station, evse in await db.execute(
            select(Station, Connector.evse)
            .distinct()
            .join(Site, Site.id == Station.site_id)
            .join(Connector, Connector.station_id == Station.id)
            .where(
                Station.organisation_id == organisation_id, Station.site_id == site_id, IS_SHARED
            )
        )
    ]
    if uid is None:
        return found[0] if len(found) == 1 else None
    for station, evse in found:
        if str(shown.evse_uid(station.id, site_id, evse)) == uid.lower():
            return station, evse
    return None
