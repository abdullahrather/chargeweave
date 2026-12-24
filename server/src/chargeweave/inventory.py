"""Sites and the charging stations at them."""

import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from psycopg.errors import ForeignKeyViolation
from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.accounts import Line
from chargeweave.changes import plan_soon
from chargeweave.gateway.events import HEARTBEAT_SECONDS, Status
from chargeweave.models import (
    Circuit,
    Connector,
    InvoiceDetails,
    Organisation,
    Site,
    Station,
    sorted_as_read,
)
from chargeweave.organisations import Name
from chargeweave.permissions import Permissions
from chargeweave.problems import Problem, not_found, problems
from chargeweave.roaming.shown import RoamingAddress
from chargeweave.security import hash_token
from chargeweave.tenancy import InOrganisation

# Two heartbeats missed, and a bit.
SILENCE = timedelta(seconds=2.2 * HEARTBEAT_SECONDS)

# Part of the address the charger connects to, and its user name there: what OCPP 2.0.1 allows,
# without the characters that mean something in addresses or in Basic authentication.
Identity = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=48, pattern=r"^[A-Za-z0-9._-]*$"
    ),
]


# What each site's charging points do. The cable in use speaks for its charging point, and a free
# one before one that doesn't work.
_COUNT = text("""
    WITH seen AS (
        SELECT id, site_id,
            connection_id IS NOT NULL AND coalesce(last_seen_at > now() - :silence, false) AS online
        FROM stations WHERE organisation_id = :organisation
    ), points AS (
        SELECT site_id, min(CASE connectors.status
            WHEN 'charging' THEN 1
            WHEN 'available' THEN 3
            WHEN 'faulted' THEN 4
            WHEN 'unavailable' THEN 5
            ELSE 2 END) AS state
        FROM seen JOIN connectors ON station_id = id
        WHERE online AND organisation_id = :organisation
        GROUP BY site_id, id, evse
    )
    SELECT site_id, stations, offline, coalesce(charging, 0) AS charging, coalesce(busy, 0) AS busy,
        coalesce(free, 0) AS free, coalesce(out_of_order, 0) AS out_of_order
    FROM (
        SELECT site_id, count(*) AS stations, count(*) FILTER (WHERE NOT online) AS offline
        FROM seen GROUP BY site_id
    ) AS of_stations LEFT JOIN (
        SELECT site_id, count(*) FILTER (WHERE state = 1) AS charging,
            count(*) FILTER (WHERE state = 2) AS busy,
            count(*) FILTER (WHERE state = 3) AS free,
            count(*) FILTER (WHERE state > 3) AS out_of_order
        FROM points GROUP BY site_id
    ) AS of_points USING (site_id)
""")


class Position(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Stay(BaseModel):
    """What cars at a site have in common, so that they can wait for cheap electricity."""

    hours: Annotated[int, Field(ge=1, le=48)] = Field(
        description="How long they usually stay at least."
    )
    kwh: Annotated[int, Field(ge=1, le=500)] = Field(
        description="What each needs until then at most."
    )


class StayIn(BaseModel):
    stay: Stay | None = Field(description="Null: every car charges at once.")


class GuestsIn(BaseModel):
    reserve: Annotated[int, Field(ge=20, le=5000)] | None = Field(
        description="What guests have to reserve on their card, in whole euros or whatever the "
        "prices are in. Null: only cards that are known can charge."
    )


class SharedIn(BaseModel):
    address: RoamingAddress | None = Field(description="Null: partners don't see the site.")


type Cents = Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, allow_inf_nan=False)]


class TariffIn(BaseModel):
    """What counts besides the exchange price when a site has solar power, in cents for a kWh."""

    on_top: Cents = Field(description="Paid on top for grid, taxes and everything else.")
    fed_in: Cents = Field(description="Earned with solar power that is fed into the grid.")


class Tariff(BaseModel):
    on_top: float
    fed_in: float


class SiteIn(BaseModel):
    name: Name
    address: Annotated[Line, Field(min_length=1)]
    position: Position | None = Field(
        default=None, description="On the map. A change that leaves it out keeps it."
    )


class SiteOut(BaseModel):
    id: UUID
    name: str
    address: str
    position: Position | None
    stay: Stay | None = Field(description="Null if cars don't wait for cheap electricity.")
    tariff: Tariff | None = Field(
        description="In cents for a kWh. Null for technicians, who see no prices."
    )
    guest_reserve: int | None = Field(
        description="What guests have to reserve on their card. Null if they can't pay here, "
        "and for technicians."
    )
    roaming: RoamingAddress | None = Field(
        description="Its address for roaming partners. Null if they don't see it."
    )


class Points(BaseModel):
    """Charging points of connected stations by what they do, and stations that aren't connected."""

    free: int = 0
    charging: int = 0
    busy: int = Field(default=0, description="In use, but no energy flows.")
    out_of_order: int = 0
    offline: int = Field(default=0, description="Stations, not charging points.")


class SiteWithCounts(SiteOut):
    stations: int = Field(description="How many stations are there.")
    points: Points


class Outlet(BaseModel):
    """What the charging points of a station have for cars."""

    kilowatts: Annotated[float, Field(ge=1, le=1000)] = Field(
        description="The most that each gives, to one decimal."
    )
    plug: Literal["type_2", "ccs", "chademo"]


class OutletIn(BaseModel):
    outlet: Outlet | None


class StationName(BaseModel):
    name: Name


class StationIn(StationName):
    identity: Identity = Field(description="What the charger calls itself when it connects.")


class ConnectorOut(BaseModel):
    evse: int = Field(description="The charging point: it serves one car at a time.")
    connector: int = Field(description="The cable or socket of the charging point.")
    status: Status
    error: str | None
    updated_at: datetime = Field(description="When its status last changed.")


type Phases = Literal["L1L2L3", "L2L3L1", "L3L1L2", "L1L3L2", "L2L1L3", "L3L2L1", "L1", "L2", "L3"]


class Wiring(BaseModel):
    """How a station is connected to the grid."""

    circuit_id: UUID = Field(description="A circuit of the station's site.")
    amps: Annotated[int, Field(ge=6, le=1000)] = Field(
        description="The most that each of its charging points can take from each phase."
    )
    phases: Phases = Field(
        description="The phases of the circuit that the station's own L1, L2 and L3 are on, or"
        " the only one it has. Cars that charge on one phase use the station's L1."
    )


# Squares of a site plan, in each direction.
MOST_SQUARES = 40
Square = Annotated[int, Field(ge=0, lt=MOST_SQUARES)]


class Spot(BaseModel):
    """A square on the plan of a site, counted from zero at the top left."""

    column: Square
    row: Square


class Placed(Spot):
    station_id: UUID


class SitePlan(BaseModel):
    stations: Annotated[list[Placed], Field(max_length=MOST_SQUARES**2)] = Field(
        description="Those of the site that aren't here are on the plan no longer."
    )

    @field_validator("stations")
    @classmethod
    def _one_each(cls, stations: list[Placed]) -> list[Placed]:
        squares = {(one.column, one.row) for one in stations}
        if not len(squares) == len({one.station_id for one in stations}) == len(stations):
            raise ValueError("one square for each station, and one station on each square")
        return stations


class StationOut(BaseModel):
    id: UUID
    site_id: UUID
    name: str
    identity: str
    online: bool
    last_seen_at: datetime | None
    ocpp_version: str | None
    vendor: str | None
    model: str | None
    serial_number: str | None
    firmware_version: str | None
    status: Status | None = Field(description="Of the station as a whole, if it reports one.")
    error: str | None
    keeps_cards: bool = Field(
        description="Whether it has the organisation's current cards itself, so that they can"
        " charge without a connection."
    )
    wiring: Wiring | None = Field(description="Null while it hangs on no circuit.")
    spot: Spot | None = Field(description="Where it is on the plan of the site, if it is there.")
    outlet: Outlet | None = Field(description="Null as long as nobody has said so.")
    guest_code: str = Field(description="What the addresses of its pages for guests contain.")
    connectors: list[ConnectorOut]


class StationPassword(BaseModel):
    password: str = Field(description="For the charger's settings. It can't be shown again.")


class NewStation(StationOut, StationPassword):
    pass


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Sites and stations"])


@router.get(
    "/sites",
    operation_id="listSites",
    summary="All sites",
    responses=problems(401, 404, 422),
)
async def list_sites(tenant: InOrganisation) -> list[SiteWithCounts]:
    async with tenant.as_anyone() as db:
        rows = await db.execute(_COUNT, {"organisation": tenant.id, "silence": SILENCE})
        counts = {row.site_id: row for row in rows}
        sites = await db.scalars(
            select(Site)
            .where(Site.organisation_id == tenant.id)
            .order_by(sorted_as_read(Site.name), Site.id)
        )
        return [
            SiteWithCounts(
                **_describe_site(site, tenant.permissions).model_dump(),
                stations=counts[site.id].stations if site.id in counts else 0,
                points=Points.model_validate(counts.get(site.id, Points()), from_attributes=True),
            )
            for site in sites
        ]


@router.post(
    "/sites",
    status_code=201,
    operation_id="createSite",
    summary="Add a site (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def create_site(tenant: InOrganisation, body: SiteIn) -> SiteOut:
    async with tenant.may("network.manage") as db:
        site = Site(organisation_id=tenant.id, name=body.name, address=body.address)
        _place(site, body.position)
        db.add(site)
        tenant.record(db, "site.created", name=body.name)
        await db.flush()
        return _describe_site(site, tenant.permissions)


@router.get(
    "/sites/{site_id}",
    operation_id="getSite",
    summary="One site",
    responses=problems(401, 404, 422),
)
async def get_site(tenant: InOrganisation, site_id: UUID) -> SiteOut:
    async with tenant.as_anyone() as db:
        site = await find_site(db, tenant.id, site_id)
        return _describe_site(site, tenant.permissions)


@router.patch(
    "/sites/{site_id}",
    operation_id="changeSite",
    summary="Change a site's name and address (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def change_site(tenant: InOrganisation, site_id: UUID, body: SiteIn) -> SiteOut:
    async with tenant.may("network.manage") as db:
        site = await find_site(db, tenant.id, site_id)
        site.name, site.address = body.name, body.address
        if "position" in body.model_fields_set:
            _place(site, body.position)
        if db.is_modified(site):
            tenant.record(db, "site.changed", name=body.name)
        return _describe_site(site, tenant.permissions)


@router.put(
    "/sites/{site_id}/stay",
    operation_id="setStay",
    summary="Say how long cars usually stay and what they need (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def set_stay(tenant: InOrganisation, site_id: UUID, body: StayIn) -> SiteOut:
    async with tenant.may("network.manage") as db:
        site = await find_site(db, tenant.id, site_id)
        stay = body.stay
        site.stay_hours = stay.hours if stay else None
        site.stay_kwh = stay.kwh if stay else None
        if db.is_modified(site):
            if stay:
                numbers = {"hours": str(stay.hours), "kwh": str(stay.kwh)}
                tenant.record(db, "stay.changed", name=site.name, **numbers)
            else:
                tenant.record(db, "stay.removed", name=site.name)
            await plan_soon(db, tenant.id, site_id)
        return _describe_site(site, tenant.permissions)


@router.put(
    "/sites/{site_id}/plan",
    status_code=204,
    operation_id="arrangeSite",
    summary="Say where the stations are on the plan of the site (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def arrange_site(tenant: InOrganisation, site_id: UUID, body: SitePlan) -> None:
    async with tenant.may("network.manage") as db:
        # One plan at a time.
        site = await find_site(db, tenant.id, site_id, lock=True)
        here = (Station.organisation_id == tenant.id) & (Station.site_id == site_id)
        stations = {
            station.id: station for station in await db.scalars(select(Station).where(here))
        }
        if any(one.station_id not in stations for one in body.stations):
            raise not_found()
        before = {
            (station.id, station.plan_column, station.plan_row)
            for station in stations.values()
            if station.plan_column is not None
        }
        if before == {(one.station_id, one.column, one.row) for one in body.stations}:
            return
        # First off the plan, because two may change places.
        for station in stations.values():
            station.plan_column = station.plan_row = None
        await db.flush()
        for one in body.stations:
            station = stations[one.station_id]
            station.plan_column, station.plan_row = one.column, one.row
        tenant.record(db, "site.arranged", name=site.name)


@router.put(
    "/sites/{site_id}/tariff",
    operation_id="setTariff",
    summary="Say what electricity costs besides, and what solar power earns (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def set_tariff(tenant: InOrganisation, site_id: UUID, body: TariffIn) -> SiteOut:
    async with tenant.may("prices.manage") as db:
        site = await find_site(db, tenant.id, site_id)
        site.on_top, site.fed_in = body.on_top, body.fed_in
        if db.is_modified(site):
            numbers = {"on_top": f"{body.on_top:.2f}", "fed_in": f"{body.fed_in:.2f}"}
            tenant.record(db, "tariff.changed", name=site.name, **numbers)
            await plan_soon(db, tenant.id, site_id)
        return _describe_site(site, tenant.permissions)


@router.put(
    "/sites/{site_id}/guests",
    operation_id="setGuests",
    summary="Say whether guests can pay with a card of their bank (owners and operators)",
    description="Who the invoices are from has to be known first.",
    responses=problems(401, 403, 404, 409, 422),
)
async def set_guests(tenant: InOrganisation, site_id: UUID, body: GuestsIn) -> SiteOut:
    async with tenant.may("prices.manage") as db:
        site = await find_site(db, tenant.id, site_id)
        if body.reserve and await db.get(InvoiceDetails, tenant.id) is None:
            raise Problem(409, "invoice_details_missing", "Say who the invoices are from first.")
        site.guest_reserve = body.reserve
        if db.is_modified(site):
            if body.reserve:
                tenant.record(db, "guests.allowed", name=site.name, reserve=str(body.reserve))
            else:
                tenant.record(db, "guests.refused", name=site.name)
        return _describe_site(site, tenant.permissions)


@router.put(
    "/sites/{site_id}/roaming",
    operation_id="shareSite",
    summary="Say whether roaming partners see the site (owners and operators)",
    description="409 `no_position` if it isn't on the map. Partners see those of its stations "
    "that have connected before and whose plug and power are known.",
    responses=problems(401, 403, 404, 409, 422),
)
async def share_site(tenant: InOrganisation, site_id: UUID, body: SharedIn) -> SiteOut:
    async with tenant.may("network.manage") as db:
        site = await find_site(db, tenant.id, site_id)
        if body.address and (site.latitude is None or site.longitude is None):
            raise Problem(409, "no_position", "Put the site on the map first.")
        shared = body.address.model_dump() if body.address else None
        if shared != site.roaming_address:
            site.roaming_address = shared
            tenant.record(db, "site.shared" if shared else "site.unshared", name=site.name)
        return _describe_site(site, tenant.permissions)


@router.delete(
    "/sites/{site_id}",
    status_code=204,
    operation_id="deleteSite",
    summary="Delete a site without stations (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def delete_site(tenant: InOrganisation, site_id: UUID) -> None:
    async with tenant.may("network.manage") as db:
        site = await find_site(db, tenant.id, site_id)
        tenant.record(db, "site.deleted", name=site.name)
        await db.delete(site)
        try:
            await db.flush()
        except IntegrityError as error:
            raise Problem(409, "site_not_empty", "Remove the site's stations first.") from error


@router.get(
    "/stations",
    operation_id="listStations",
    summary="All charging stations, or those at some sites",
    responses=problems(401, 404, 422),
)
async def list_stations(
    tenant: InOrganisation, site_id: Annotated[list[UUID] | None, Query(max_length=100)] = None
) -> list[StationOut]:
    query = (
        select(Station)
        .where(Station.organisation_id == tenant.id)
        .order_by(sorted_as_read(Station.name), Station.id)
    )
    if site_id:
        query = query.where(Station.site_id.in_(site_id))
    async with tenant.as_anyone() as db:
        return await describe_stations(db, tenant.id, list(await db.scalars(query)))


@router.post(
    "/sites/{site_id}/stations",
    status_code=201,
    operation_id="createStation",
    summary="Add a charging station (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def create_station(tenant: InOrganisation, site_id: UUID, body: StationIn) -> NewStation:
    password, password_hash = _new_password()
    async with tenant.may("network.manage") as db:
        await find_site(db, tenant.id, site_id)
        station = Station(
            organisation_id=tenant.id,
            site_id=site_id,
            name=body.name,
            identity=body.identity,
            password_hash=password_hash,
        )
        db.add(station)
        tenant.record(db, "station.created", name=body.name)
        try:
            await db.flush()
        except IntegrityError as error:
            if isinstance(error.orig, ForeignKeyViolation):  # the site was deleted just now
                raise not_found() from error
            raise Problem(
                409, "identity_taken", "Another station of the organisation has this identity."
            ) from error
        [described] = await describe_stations(db, tenant.id, [station])
        return NewStation(**described.model_dump(), password=password)


@router.get(
    "/stations/{station_id}",
    operation_id="getStation",
    summary="One charging station",
    responses=problems(401, 404, 422),
)
async def get_station(tenant: InOrganisation, station_id: UUID) -> StationOut:
    async with tenant.as_anyone() as db:
        station = await find_station(db, tenant.id, station_id)
        [described] = await describe_stations(db, tenant.id, [station])
        return described


@router.patch(
    "/stations/{station_id}",
    operation_id="renameStation",
    summary="Rename a charging station (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def rename_station(tenant: InOrganisation, station_id: UUID, body: StationName) -> StationOut:
    async with tenant.may("network.manage") as db:
        station = await find_station(db, tenant.id, station_id)
        if station.name != body.name:
            tenant.record(db, "station.renamed", before=station.name, after=body.name)
            station.name = body.name
        [described] = await describe_stations(db, tenant.id, [station])
        return described


@router.put(
    "/stations/{station_id}/outlet",
    operation_id="setOutlet",
    summary="Say how much its charging points give, and with which plug (owners and operators)",
    description="Drivers see it on the map.",
    responses=problems(401, 403, 404, 422),
)
async def set_outlet(tenant: InOrganisation, station_id: UUID, body: OutletIn) -> StationOut:
    async with tenant.may("network.manage") as db:
        station = await find_station(db, tenant.id, station_id)
        wanted = body.outlet
        station.kilowatts = round(Decimal(str(wanted.kilowatts)), 1) if wanted else None
        station.plug = wanted.plug if wanted else None
        if db.is_modified(station):
            tenant.record(db, "station.outlet_changed", name=station.name)
        [described] = await describe_stations(db, tenant.id, [station])
        return described


@router.post(
    "/stations/{station_id}/password",
    operation_id="replaceStationPassword",
    summary="Give a charging station a new password (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def replace_station_password(tenant: InOrganisation, station_id: UUID) -> StationPassword:
    password, password_hash = _new_password()
    async with tenant.may("network.manage") as db:
        station = await find_station(db, tenant.id, station_id)
        station.password_hash = password_hash
        # Whoever is connected with the old one has to sign in again.
        station.connection_id = None
        tenant.record(db, "station.password_replaced", name=station.name)
    return StationPassword(password=password)


@router.delete(
    "/stations/{station_id}",
    status_code=204,
    operation_id="deleteStation",
    summary="Remove a charging station (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def delete_station(tenant: InOrganisation, station_id: UUID) -> None:
    async with tenant.may("network.manage") as db:
        station = await find_station(db, tenant.id, station_id)
        tenant.record(db, "station.deleted", name=station.name)
        await db.delete(station)


def _place(site: Site, position: Position | None) -> None:
    site.latitude = position.latitude if position else None
    site.longitude = position.longitude if position else None


def _describe_site(site: Site, permissions: Permissions) -> SiteOut:
    position = None
    if site.latitude is not None and site.longitude is not None:
        position = Position(latitude=site.latitude, longitude=site.longitude)
    stay = None
    if site.stay_hours is not None and site.stay_kwh is not None:
        stay = Stay(hours=site.stay_hours, kwh=site.stay_kwh)
    prices = "business.see" in permissions
    return SiteOut(
        id=site.id,
        name=site.name,
        address=site.address,
        position=position,
        stay=stay,
        tariff=Tariff(on_top=float(site.on_top), fed_in=float(site.fed_in)) if prices else None,
        guest_reserve=site.guest_reserve if prices else None,
        roaming=RoamingAddress.model_validate(site.roaming_address)
        if site.roaming_address
        else None,
    )


async def describe_stations(
    db: AsyncSession, organisation_id: UUID, stations: list[Station]
) -> list[StationOut]:
    connectors: dict[UUID, list[ConnectorOut]] = {station.id: [] for station in stations}
    for row in await db.scalars(
        select(Connector)
        .where(Connector.organisation_id == organisation_id, Connector.station_id.in_(connectors))
        .order_by(Connector.evse, Connector.connector)
    ):
        connectors[row.station_id].append(ConnectorOut.model_validate(row, from_attributes=True))
    version = await db.scalar(
        select(Organisation.cards_version).where(Organisation.id == organisation_id)
    )
    return [
        StationOut.model_validate(
            {
                **{name: getattr(station, name, None) for name in StationOut.model_fields},
                "online": is_online(station),
                "keeps_cards": version == station.cards_version > 0,
                "wiring": {
                    "circuit_id": station.circuit_id,
                    "amps": station.amps,
                    "phases": station.phases,
                }
                if station.circuit_id
                else None,
                "spot": None
                if station.plan_column is None
                else {"column": station.plan_column, "row": station.plan_row},
                "outlet": None
                if station.plug is None
                else {"kilowatts": station.kilowatts, "plug": station.plug},
                "connectors": connectors[station.id],
            }
        )
        for station in stations
    ]


def is_online(station: Station) -> bool:
    # A gateway that crashed can't say its stations are gone. Their silence does.
    return (
        station.connection_id is not None
        and station.last_seen_at is not None
        and station.last_seen_at > datetime.now(UTC) - SILENCE
    )


def _new_password() -> tuple[str, bytes]:
    # OCPP allows 40 characters at most. It is random, so a fast hash is enough.
    password = secrets.token_urlsafe(24)
    return password, hash_token(password)


async def find_site(
    db: AsyncSession, organisation_id: UUID, site_id: UUID, *, lock: bool = False
) -> Site:
    query = select(Site).where(Site.organisation_id == organisation_id, Site.id == site_id)
    site = await db.scalar(query.with_for_update() if lock else query)
    if site is None:
        raise not_found()
    return site


async def find_station(db: AsyncSession, organisation_id: UUID, station_id: UUID) -> Station:
    station = await db.scalar(
        select(Station).where(Station.organisation_id == organisation_id, Station.id == station_id)
    )
    if station is None:
        raise not_found()
    return station


async def find_circuit(db: AsyncSession, organisation_id: UUID, circuit_id: UUID) -> Circuit:
    circuit = await db.scalar(
        select(Circuit).where(Circuit.organisation_id == organisation_id, Circuit.id == circuit_id)
    )
    if circuit is None:
        raise not_found()
    return circuit
