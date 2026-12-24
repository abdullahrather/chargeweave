"""How partners describe their stations and prices in OCPI 2.2.1. https://github.com/ocpi/ocpi

Only what we use of it is kept. A word that we don't know, such as a new kind of plug, is no reason
to do without all the rest.
"""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    PlainSerializer,
    StringConstraints,
)

from chargeweave.roaming.handshake import Country, Party


def words(most: int, *, least: int = 0) -> StringConstraints:
    # PostgreSQL has no place for this one character.
    return StringConstraints(min_length=least, max_length=most, pattern=r"^[^\x00]*$")


def _utc(at: datetime) -> datetime:
    """Without a time zone it is UTC in OCPI."""
    return at.astimezone(UTC) if at.tzinfo else at.replace(tzinfo=UTC)


def _zone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (KeyError, ValueError, OSError) as error:
        raise ValueError("no such time zone") from error
    return name


type Id = Annotated[str, words(36, least=1)]
type Moment = Annotated[datetime, AfterValidator(_utc)]
type Number = Annotated[
    Decimal, Field(ge=-1_000_000_000, le=1_000_000_000), PlainSerializer(float, when_used="json")
]
type Word = Annotated[str, words(60)]


class Owned(BaseModel):
    """Something of one of the partner's parties."""

    country_code: Country
    party_id: Party
    id: Id
    last_updated: Moment


class Connector(BaseModel):
    id: Id
    standard: Word
    format: Word
    power_type: Word
    max_voltage: int
    max_amperage: int
    max_electric_power: int | None = None
    tariff_ids: list[Id] = []
    last_updated: Moment


class Evse(BaseModel):
    uid: Id
    evse_id: Annotated[str, words(48)] | None = None
    status: Word
    capabilities: list[Word] = []
    connectors: Annotated[list[Connector], Field(min_length=1)]
    floor_level: Word | None = None
    physical_reference: Word | None = None
    last_updated: Moment


class Coordinates(BaseModel):
    latitude: Annotated[str, StringConstraints(pattern=r"^-?[0-9]{1,2}(\.[0-9]{1,15})?$")]
    longitude: Annotated[str, StringConstraints(pattern=r"^-?[0-9]{1,3}(\.[0-9]{1,15})?$")]


class Location(Owned):
    publish: bool
    name: Annotated[str, words(255)] | None = None
    address: Annotated[str, words(255)]
    city: Annotated[str, words(255)]
    postal_code: Word | None = None
    country: Annotated[str, words(3)]
    coordinates: Coordinates
    time_zone: Annotated[str, StringConstraints(max_length=255), AfterValidator(_zone)]
    evses: list[Evse] = []


class Price(BaseModel):
    excl_vat: Number
    incl_vat: Number | None = None


class PriceComponent(BaseModel):
    type: Literal["ENERGY", "FLAT", "PARKING_TIME", "TIME"]
    price: Number
    vat: Number | None = None
    step_size: Annotated[int, Field(ge=0, le=1_000_000_000)]


class Restrictions(BaseModel):
    start_time: time | None = None
    end_time: time | None = None
    start_date: date | None = None
    end_date: date | None = None
    min_kwh: Number | None = None
    max_kwh: Number | None = None
    min_current: Number | None = None
    max_current: Number | None = None
    min_power: Number | None = None
    max_power: Number | None = None
    min_duration: int | None = None
    max_duration: int | None = None
    day_of_week: list[
        Literal["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
    ] = []
    reservation: Word | None = None


class Element(BaseModel):
    price_components: Annotated[list[PriceComponent], Field(min_length=1)]
    restrictions: Restrictions | None = None


class DisplayText(BaseModel):
    language: Word
    text: Annotated[str, words(512)]


class Tariff(Owned):
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
    type: Word | None = None
    tariff_alt_text: list[DisplayText] = []
    min_price: Price | None = None
    max_price: Price | None = None
    elements: Annotated[list[Element], Field(min_length=1)]
    start_date_time: Moment | None = None
    end_date_time: Moment | None = None
