"""What the organisation sees of its partners: where its cards can charge and what that costs, what
they do there, and the bills for it.
"""

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, and_, case, func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from chargeweave.models import Card, Partner, PartnerBill, PartnerObject
from chargeweave.problems import not_found, problems
from chargeweave.roaming.handshake import Country, Party
from chargeweave.roaming.reckoning import Why
from chargeweave.roaming.shown import PLUGS
from chargeweave.roaming.theirs import (
    Connector,
    Id,
    Location,
    PriceComponent,
    Restrictions,
    Session,
    Tariff,
)
from chargeweave.tenancy import InOrganisation

router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Roaming"])

# Those that the partner may never send a bill for shouldn't push out the ones that go on.
MOST_SESSIONS = 100

type PartnerPointState = Literal["free", "taken", "out_of_order", "unknown"]
type PriceKind = Literal["energy", "charging_time", "parking_time", "flat"]
type BillProblem = Literal[
    "card", "time", "energy", "prices", "total", "takes_back_nothing", "twice"
]

STATES: dict[str, PartnerPointState] = {
    "AVAILABLE": "free",
    "BLOCKED": "taken",
    "CHARGING": "taken",
    "RESERVED": "taken",
    "INOPERATIVE": "out_of_order",
    "OUTOFORDER": "out_of_order",
    "PLANNED": "out_of_order",
}
KINDS: dict[str, PriceKind] = {
    "ENERGY": "energy",
    "TIME": "charging_time",
    "PARKING_TIME": "parking_time",
    "FLAT": "flat",
}
OUR_PLUGS = {standard: plug for plug, standard in PLUGS.items()}


class Whose(BaseModel):
    partner_id: UUID | None = Field(description="None once the partner is deleted.")
    partner: str
    country_code: str
    party_id: str


class PartnerPlace(BaseModel):
    name: str | None
    address: str
    postal_code: str | None
    city: str
    country: str = Field(description="Three letters.")


class PartnerSite(Whose, PartnerPlace):
    id: str
    points: int
    free: int


class PartnerConnector(BaseModel):
    id: str
    plug: str = Field(description="Our word for it, or OCPI's if we have none.")
    kilowatts: Decimal
    tariff_ids: list[str]


class PartnerPoint(BaseModel):
    uid: str
    number: str | None = Field(description="What stands on the station.")
    state: PartnerPointState
    connectors: list[PartnerConnector]


class PartnerPrice(BaseModel):
    kind: PriceKind
    net: Decimal | None = Field(description="For a kWh or an hour, or once.")
    gross: Decimal | None = Field(description="One of them is none if the tax isn't known.")
    limits: Restrictions | None = Field(description="When it counts. The first that fits does.")


class PartnerTariff(BaseModel):
    id: str
    currency: str
    texts: dict[str, str] = Field(description="The partner's own words, by language.")
    prices: list[PartnerPrice]
    least_net: Decimal | None
    most_net: Decimal | None


class PartnerSiteDetails(PartnerSite):
    latitude: float
    longitude: float
    time_zone: str
    charging_points: list[PartnerPoint]
    tariffs: list[PartnerTariff]


class BilledCard(BaseModel):
    id: UUID
    label: str


class PartnerSessionOut(Whose):
    id: str
    place: PartnerPlace | None = Field(description="None if the partner hasn't told us of it.")
    started_at: datetime
    ended_at: datetime | None
    goes_on: bool
    kwh: Decimal
    card: BilledCard | None
    currency: str
    net: Decimal | None = Field(description="So far, if the partner says it.")


class PartnerBillOut(Whose):
    id: UUID
    number: str
    place: PartnerPlace
    started_at: datetime
    ended_at: datetime
    kwh: Decimal
    card: BilledCard | None
    currency: str
    net: Decimal
    gross: Decimal | None
    problems: list[BillProblem] = Field(
        description="`twice` is on each bill for a session that an earlier one is for already."
    )
    expected_net: Decimal | None = Field(description="What it should be by the prices in it.")
    unchecked: Why | None = Field(description="Why that can't be said.")
    takes_back: str | None = Field(description="The number of the bill that this one cancels.")
    taken_back: bool


@router.get(
    "/partner-sites",
    operation_id="listPartnerSites",
    summary="Where partners have stations, by city",
    responses=problems(401, 403, 404, 422),
)
async def list_partner_sites(
    tenant: InOrganisation,
    search: Annotated[
        str, Query(max_length=100, description="Words of the name, address or partner.")
    ] = "",
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[PartnerSite]:
    body = PartnerObject.body
    parts = [body[name].astext for name in ("name", "address", "postal_code", "city")]
    words = func.lower(func.concat_ws(" ", *parts, Partner.name))
    query = (
        select(PartnerObject, Partner.name)
        .join(Partner, Partner.id == PartnerObject.partner_id)
        .where(
            *_shown(tenant.id),
            *(func.strpos(words, word) > 0 for word in search.lower().replace("\0", "").split()),
        )
        .order_by(
            func.lower(body["city"].astext),
            func.lower(body["address"].astext),
            PartnerObject.partner_id,
            PartnerObject.country_code,
            PartnerObject.party_id,
            PartnerObject.id,
        )
        .offset(offset)
        .limit(limit)
    )
    async with tenant.may("business.see") as db:
        return [
            PartnerSite.model_validate(_site(one, partner))
            for one, partner in await db.execute(query)
        ]


def _shown(organisation_id: UUID) -> tuple[ColumnElement[bool], ...]:
    """Partners say of some locations that they aren't for everybody's eyes."""
    return (
        PartnerObject.organisation_id == organisation_id,
        PartnerObject.kind == "location",
        PartnerObject.body["publish"].as_boolean(),
        Partner.state == "connected",
    )


@router.get(
    "/partners/{partner_id}/site",
    operation_id="getPartnerSite",
    summary="A partner's charging points at one place, and their prices",
    responses=problems(401, 403, 404, 422),
)
async def get_partner_site(
    tenant: InOrganisation, partner_id: UUID, country_code: Country, party_id: Party, id: Id
) -> PartnerSiteDetails:
    async with tenant.may("business.see") as db:
        found = (
            await db.execute(
                select(PartnerObject, Partner.name)
                .join(Partner, Partner.id == PartnerObject.partner_id)
                .where(
                    *_shown(tenant.id),
                    PartnerObject.partner_id == partner_id,
                    PartnerObject.country_code == country_code,
                    PartnerObject.party_id == party_id,
                    PartnerObject.id == id.lower(),
                )
            )
        ).one_or_none()
        if found is None:
            raise not_found()
        one, partner = found
        place = Location.model_validate(one.body)
        evses = [evse for evse in place.evses if evse.status != "REMOVED"]
        wanted = {
            tariff_id.lower()
            for evse in evses
            for connector in evse.connectors
            for tariff_id in connector.tariff_ids
        }
        tariffs = await db.scalars(
            select(PartnerObject.body)
            .where(
                PartnerObject.organisation_id == tenant.id,
                PartnerObject.partner_id == partner_id,
                PartnerObject.kind == "tariff",
                PartnerObject.country_code == country_code,
                PartnerObject.party_id == party_id,
                PartnerObject.id.in_(wanted),
            )
            .order_by(PartnerObject.id)
        )
        known = [tariff for tariff in map(Tariff.model_validate, tariffs) if _is_for_cards(tariff)]
    ids = {tariff.id.lower(): tariff.id for tariff in known}
    return PartnerSiteDetails.model_validate(
        {
            **_site(one, partner),
            "latitude": place.coordinates.latitude,
            "longitude": place.coordinates.longitude,
            "time_zone": place.time_zone,
            "charging_points": [
                {
                    "uid": evse.uid,
                    "number": evse.evse_id or evse.physical_reference,
                    "state": STATES.get(evse.status, "unknown"),
                    "connectors": [_connector(connector, ids) for connector in evse.connectors],
                }
                for evse in evses
            ],
            "tariffs": [_tariff(tariff) for tariff in known],
        }
    )


def _site(one: PartnerObject, partner: str) -> dict[str, Any]:
    states = [evse["status"] for evse in one.body["evses"] if evse["status"] != "REMOVED"]
    return {
        **_whose(one, partner),
        **_spot(one.body),
        "id": one.body["id"],
        "points": len(states),
        "free": states.count("AVAILABLE"),
    }


def _whose(one: PartnerObject | PartnerBill, partner: str) -> dict[str, Any]:
    return {
        "partner_id": one.partner_id,
        "partner": partner,
        "country_code": one.country_code,
        "party_id": one.party_id,
    }


def _spot(place: dict[str, Any]) -> dict[str, Any]:
    return {name: place.get(name) for name in PartnerPlace.model_fields}


def _connector(connector: Connector, tariffs: dict[str, str]) -> dict[str, Any]:
    watts = connector.max_electric_power
    if watts is None:
        # With three phases it is the voltage of one of them.
        phases = {"AC_3_PHASE": 3, "AC_2_PHASE": 2, "AC_2_PHASE_SPLIT": 2}
        watts = connector.max_voltage * connector.max_amperage
        watts *= phases.get(connector.power_type, 1)
    ids = [tariffs[id_.lower()] for id_ in connector.tariff_ids if id_.lower() in tariffs]
    return {
        "id": connector.id,
        "plug": OUR_PLUGS.get(connector.standard, connector.standard),
        "kilowatts": Decimal(watts) / 1000,
        "tariff_ids": ids,
    }


def _is_for_cards(tariff: Tariff) -> bool:
    """And not over. Others are for people who pay at the station itself."""
    over = tariff.end_date_time is not None and tariff.end_date_time <= datetime.now(UTC)
    return tariff.type != "AD_HOC_PAYMENT" and not over


def _tariff(tariff: Tariff) -> dict[str, Any]:
    return {
        "id": tariff.id,
        "currency": tariff.currency,
        "texts": {one.language.lower(): one.text for one in tariff.tariff_alt_text},
        "prices": [
            {
                "kind": KINDS[price.type],
                **_amounts(price, with_tax=tariff.tax_unknown),
                "limits": element.restrictions,
            }
            for element in tariff.elements
            for price in element.price_components
        ],
        "least_net": tariff.min_price and tariff.min_price.excl_vat,
        "most_net": tariff.max_price and tariff.max_price.excl_vat,
    }


def _amounts(price: PriceComponent, *, with_tax: bool) -> dict[str, Decimal | None]:
    if with_tax:
        return {"net": None, "gross": price.price}
    return {
        "net": price.price,
        "gross": None if price.vat is None else price.price * (1 + price.vat / 100),
    }


@router.get(
    "/partner-sessions",
    operation_id="listPartnerSessions",
    summary="What our cards do at partners' stations and there is no bill for yet, newest first",
    description=f"Those that go on come first. At most {MOST_SESSIONS}.",
    responses=problems(401, 403, 404, 422),
)
async def list_partner_sessions(tenant: InOrganisation) -> list[PartnerSessionOut]:
    billed = (
        select(PartnerBill.id)
        .where(
            PartnerBill.organisation_id == PartnerObject.organisation_id,
            PartnerBill.country_code == PartnerObject.country_code,
            PartnerBill.party_id == PartnerObject.party_id,
            PartnerBill.session_id == PartnerObject.id,
        )
        .exists()
    )
    status = PartnerObject.body["status"].astext
    query = (
        select(PartnerObject, Partner.name)
        .join(Partner, Partner.id == PartnerObject.partner_id)
        .where(
            PartnerObject.organisation_id == tenant.id,
            PartnerObject.kind == "session",
            # Nobody has charged then.
            status != "INVALID",
            ~billed,
        )
        .order_by(
            case((status == "COMPLETED", 1), else_=0),
            PartnerObject.body["start_date_time"].astext.desc(),
            PartnerObject.id,
        )
        .limit(MOST_SESSIONS)
    )
    async with tenant.may("business.see") as db:
        found = [
            (one, partner, Session.model_validate(one.body))
            for one, partner in await db.execute(query)
        ]
        places = await _places(db, tenant.id, [(one, said) for one, _, said in found])
        cards = await _cards(db, tenant.id, (said.cdr_token.uid for _, _, said in found))
    return [
        PartnerSessionOut.model_validate(
            {
                **_whose(one, partner),
                "id": said.id,
                "place": places.get(_place_key(one, said)),
                "started_at": said.start_date_time,
                "ended_at": said.end_date_time,
                "goes_on": said.end_date_time is None and said.status != "COMPLETED",
                "kwh": said.kwh,
                "card": cards.get(said.cdr_token.uid.upper()),
                "currency": said.currency,
                "net": said.total_cost and said.total_cost.excl_vat,
            }
        )
        for one, partner, said in found
    ]


type PlaceKey = tuple[UUID, str, str, str]


def _place_key(one: PartnerObject, said: Session) -> PlaceKey:
    return (one.partner_id, one.country_code, one.party_id, said.location_id.lower())


async def _places(
    db: AsyncSession, organisation_id: UUID, found: Sequence[tuple[PartnerObject, Session]]
) -> dict[PlaceKey, dict[str, Any]]:
    columns = (
        PartnerObject.partner_id,
        PartnerObject.country_code,
        PartnerObject.party_id,
        PartnerObject.id,
    )
    query = select(*columns, PartnerObject.body).where(
        PartnerObject.organisation_id == organisation_id,
        PartnerObject.kind == "location",
        tuple_(*columns).in_({_place_key(one, said) for one, said in found}),
    )
    return {
        (partner_id, country, party, id_): _spot(body)
        for partner_id, country, party, id_, body in await db.execute(query)
    }


async def _cards(
    db: AsyncSession, organisation_id: UUID, numbers: Iterable[str]
) -> dict[str, dict[str, Any]]:
    query = select(Card.number, Card.id, Card.label).where(
        Card.organisation_id == organisation_id,
        Card.number.in_({number.upper() for number in numbers}),
    )
    return {number: {"id": id_, "label": label} for number, id_, label in await db.execute(query)}


@router.get(
    "/partner-bills",
    operation_id="listPartnerBills",
    summary="What partners want for our cards' charging, the last that came first",
    description="They stay as they came. What is wrong with one is for the partner to put right, "
    "with a bill that takes it back.",
    responses=problems(401, 403, 404, 422),
)
async def list_partner_bills(
    tenant: InOrganisation,
    wrong: Annotated[
        bool, Query(description="Only those with a problem that weren't taken back.")
    ] = False,
    before: Annotated[
        UUID | None, Query(description="The last one of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[PartnerBillOut]:
    earlier = aliased(PartnerBill)
    taken_back = _is_taken_back(PartnerBill)
    twice = and_(
        PartnerBill.credits.is_(None),
        ~taken_back,
        select(earlier.id)
        .where(
            *_same_party(earlier, PartnerBill),
            earlier.session_id == PartnerBill.session_id,
            earlier.id < PartnerBill.id,
            earlier.credits.is_(None),
            ~_is_taken_back(earlier),
        )
        .exists(),
    )
    query = (
        select(PartnerBill, twice, taken_back, Card.id, Card.label)
        .outerjoin(Card, Card.id == PartnerBill.card_id)
        .where(PartnerBill.organisation_id == tenant.id)
        .order_by(PartnerBill.id.desc())
        .limit(limit)
    )
    if wrong:
        query = query.where(~taken_back, (func.cardinality(PartnerBill.problems) > 0) | twice)
    if before:
        query = query.where(PartnerBill.id < before)
    async with tenant.may("business.see") as db:
        found = (await db.execute(query)).all()
    return [
        PartnerBillOut.model_validate(
            {
                **_whose(bill, bill.partner),
                "id": bill.id,
                "number": bill.body["id"],
                "place": _spot(bill.body["cdr_location"]),
                "started_at": bill.began_at,
                "ended_at": bill.ended_at,
                "kwh": bill.kwh,
                "card": {"id": card_id, "label": label} if card_id else None,
                "currency": bill.currency,
                "net": bill.net,
                "gross": bill.gross,
                "problems": [*bill.problems, *(["twice"] if is_twice else [])],
                "expected_net": bill.expected_net,
                "unchecked": bill.unchecked,
                "takes_back": bill.body.get("credit_reference_id") if bill.body["credit"] else None,
                "taken_back": is_taken_back,
            }
        )
        for bill, is_twice, is_taken_back, card_id, label in found
    ]


def _same_party(one: Any, other: Any) -> tuple[ColumnElement[bool], ...]:
    return (
        one.organisation_id == other.organisation_id,
        one.country_code == other.country_code,
        one.party_id == other.party_id,
    )


def _is_taken_back(bill: Any) -> ColumnElement[bool]:
    back = aliased(PartnerBill)
    return (
        select(back.id)
        .where(*_same_party(back, bill), back.credits == bill.number, bill.credits.is_(None))
        .exists()
    )
