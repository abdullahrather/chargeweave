"""How partners describe their stations and prices in OCPI 2.2.1, which 2.3.0 is translated to.

Only what we use of it is kept. A word that we don't know, such as a new kind of plug, is no reason
to do without all the rest.
"""

from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    PlainSerializer,
    StringConstraints,
    model_validator,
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
type Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]


class Said(BaseModel):
    @model_validator(mode="before")
    @classmethod
    def _without_nothing(cls, said: Any) -> Any:
        """Some say that they have nothing to say, also where a list would be."""
        if isinstance(said, dict):
            return {name: value for name, value in said.items() if value is not None}
        return said


class Owned(Said):
    """Something of one of the partner's parties."""

    country_code: Country
    party_id: Party
    id: Id
    last_updated: Moment


class Connector(Said):
    id: Id
    standard: Word
    format: Word
    power_type: Word
    max_voltage: int
    max_amperage: int
    max_electric_power: int | None = None
    tariff_ids: list[Id] = []
    last_updated: Moment


class Evse(Said):
    uid: Id
    evse_id: Annotated[str, words(48)] | None = None
    status: Word
    capabilities: list[Word] = []
    connectors: Annotated[list[Connector], Field(min_length=1)]
    floor_level: Word | None = None
    physical_reference: Word | None = None
    last_updated: Moment


class Coordinates(Said):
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


class Price(Said):
    excl_vat: Number
    incl_vat: Number | None = None


class PriceComponent(Said):
    type: Literal["ENERGY", "FLAT", "PARKING_TIME", "TIME"]
    price: Number
    vat: Number | None = None
    step_size: Annotated[int, Field(ge=0, le=1_000_000_000)]


class Restrictions(Said):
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

    @property
    def has_clock(self) -> bool:
        whens = (self.start_time, self.end_time, self.start_date, self.end_date)
        return bool(self.day_of_week) or any(when is not None for when in whens)

    @property
    def has_power(self) -> bool:
        limits = (self.min_current, self.max_current, self.min_power, self.max_power)
        return any(limit is not None for limit in limits)


class Element(Said):
    price_components: Annotated[list[PriceComponent], Field(min_length=1)]
    restrictions: Restrictions | None = None


class DisplayText(Said):
    language: Word
    text: Annotated[str, words(512)]


class Tariff(Owned):
    currency: Currency
    type: Word | None = None
    tariff_alt_text: list[DisplayText] = []
    min_price: Price | None = None
    max_price: Price | None = None
    elements: Annotated[list[Element], Field(min_length=1)]
    start_date_time: Moment | None = None
    end_date_time: Moment | None = None
    # Not from OCPI: the prices are with taxes, and it isn't said how high these are.
    tax_unknown: bool = False


class Driver(Said):
    """Whose card or app it was."""

    country_code: Country
    party_id: Party
    uid: Id
    type: Word
    contract_id: Id


class Dimension(Said):
    type: Word
    volume: Number


class Period(Said):
    """A part of a session in which the same prices count."""

    start_date_time: Moment
    dimensions: list[Dimension] = []
    tariff_id: Id | None = None


class Session(Owned):
    start_date_time: Moment
    end_date_time: Moment | None = None
    kwh: Number
    cdr_token: Driver
    auth_method: Word
    location_id: Id
    evse_uid: Id
    connector_id: Id
    currency: Currency
    charging_periods: list[Period] = []
    total_cost: Price | None = None
    status: Word


class BilledPlace(Said):
    id: Id
    name: Annotated[str, words(255)] | None = None
    address: Annotated[str, words(255)]
    city: Annotated[str, words(255)]
    postal_code: Word | None = None
    country: Annotated[str, words(3)]
    coordinates: Coordinates
    evse_uid: Id
    evse_id: Annotated[str, words(48)]
    connector_id: Id
    connector_standard: Word
    connector_format: Word
    connector_power_type: Word


class Bill(Owned):
    """What OCPI calls a CDR."""

    # Those that take back another one may have more at the end of its id.
    id: Annotated[str, words(39, least=1)]
    start_date_time: Moment
    end_date_time: Moment
    session_id: Id | None = None
    cdr_token: Driver
    auth_method: Word
    cdr_location: BilledPlace
    currency: Currency
    tariffs: list[Tariff] = []
    charging_periods: Annotated[list[Period], Field(min_length=1)]
    total_cost: Price
    total_fixed_cost: Price | None = None
    total_energy: Number
    total_energy_cost: Price | None = None
    total_time: Number
    total_time_cost: Price | None = None
    total_parking_time: Number | None = None
    total_parking_cost: Price | None = None
    total_reservation_cost: Price | None = None
    remark: Annotated[str, words(255)] | None = None
    credit: bool = False
    credit_reference_id: Annotated[str, words(39, least=1)] | None = None


class FirstAnswer(Said):
    """Whether the partner passes a command on, and how many seconds its station has."""

    result: Word
    timeout: Annotated[int, Field(ge=0)]
    message: list[DisplayText] = []


class SecondAnswer(Said):
    """What the station said."""

    result: Word
    message: list[DisplayText] = []
