"""How OCPI 2.2.1 describes our sites, charging points and prices.

Plain functions without a database. What OCPI wants to know and nobody has told us is assumed, and
says so here. https://github.com/ocpi/ocpi
"""

from base64 import b32encode
from collections.abc import Iterator, Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Annotated, Any, Literal
from uuid import UUID, uuid5
from zoneinfo import ZoneInfo

from pydantic import BaseModel, StringConstraints

from chargeweave.pricing import HOUR, Day, Part, PartKind, Piece, Prices, Times, quarters, ratio

MIDNIGHT = time()
WEEKDAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
DIMENSIONS = {"start": "FLAT", "energy": "ENERGY", "charging": "TIME", "idle": "PARKING_TIME"}
PLUGS = {"type_2": "IEC_62196_T2", "ccs": "IEC_62196_T2_COMBO", "chademo": "CHADEMO"}


def _text(most: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=most)


class RoamingAddress(BaseModel):
    """The parts of an address that partners need one by one."""

    street: Annotated[str, _text(255)]
    postal_code: Annotated[str, _text(10)]
    city: Annotated[str, _text(45)]
    # Those with the same clock as our prices.
    country: Literal[
        "AUT", "BEL", "CHE", "CZE", "DEU", "DNK", "FRA", "ITA", "LIE", "LUX", "NLD", "NOR", "POL",
        "SWE",
    ]  # fmt: skip


def location(
    name: str, address: RoamingAddress, latitude: float, longitude: float, zone: str
) -> dict[str, Any]:
    return {
        "publish": True,
        "name": name[:255],
        "address": address.street,
        "postal_code": address.postal_code,
        "city": address.city,
        "country": address.country,
        "coordinates": {"latitude": f"{latitude:.6f}", "longitude": f"{longitude:.6f}"},
        "time_zone": zone,
    }


def place(
    site_id: UUID, location: dict[str, Any], number: str, plug: str, kilowatts: Decimal
) -> dict[str, Any]:
    """Where a partner's driver charges, to be kept for the bill. `number` is of the station."""
    kept = ("name", "address", "postal_code", "city", "country", "coordinates")
    return {
        "location": {"id": str(site_id), **{name: location[name] for name in kept}},
        "number": number,
        "plug": plug,
        "kilowatts": str(kilowatts),
    }


def station_number(country: str | None, party: str | None, guest_code: str) -> str:
    return f"{country}*{party}*E{guest_code.upper()}"


def evse_uid(station_id: UUID, site_id: UUID, evse: int) -> UUID:
    """Another one at another site: there, a station that was moved is a new one to partners."""
    return uuid5(station_id, f"{site_id}/{evse}")


def evse(
    *,
    evse_id: str,
    name: str,
    status: str,
    connectors: list[int],
    plug: str,
    kilowatts: Decimal,
    tariffs: list[UUID],
) -> dict[str, Any]:
    described: dict[str, Any] = {
        "evse_id": evse_id,
        "status": status,
        "capabilities": ["REMOTE_START_STOP_CAPABLE", "RFID_READER", "UNLOCK_CAPABLE"],
        "connectors": [
            {"id": str(number), **_connector(plug, kilowatts), "tariff_ids": [*map(str, tariffs)]}
            for number in connectors
        ],
    }
    if len(name) <= 16:
        described["physical_reference"] = name
    return described


def _connector(plug: str, kilowatts: Decimal) -> dict[str, Any]:
    watts = int(kilowatts * 1000)
    if plug == "type_2":
        # Up to 32 A there may be one phase. More than 32 A has a cable of its own.
        phases = 1 if watts <= 7400 else 3
        kind, volts, amps = f"AC_{phases}_PHASE", 230, round(watts / 230 / phases)
        cable = watts > 22_100
    else:
        # What the plug allows. The power says what the station really gives.
        kind, cable = "DC", True
        volts, amps = (1000, 500) if plug == "ccs" else (500, 125)
        amps = max(amps, -(-watts // volts))
    return {
        "standard": PLUGS[plug],
        "format": "CABLE" if cable else "SOCKET",
        "power_type": kind,
        "max_voltage": volts,
        "max_amperage": amps,
        "max_electric_power": watts,
    }


def status(*, online: bool, reserved: bool, connectors: set[str]) -> str:
    """Of a charging point, from what its connectors say."""
    if not online:
        return "UNKNOWN"
    if connectors <= {"faulted"}:
        return "OUTOFORDER"
    if connectors <= {"faulted", "unavailable"}:
        return "INOPERATIVE"
    if connectors - {"available", "reserved", "faulted", "unavailable"}:
        return "CHARGING"
    return "RESERVED" if reserved or "reserved" in connectors else "AVAILABLE"


def tariff(
    prices: Prices, valid_from: datetime, valid_until: datetime | None, today: date
) -> dict[str, Any]:
    """Without the tax, as OCPI has it. `today` because seasons need a year there."""
    elements = [
        {
            "price_components": [_component(part, prices.tax_percent)],
            **({"restrictions": when} if when else {}),
        }
        for part in prices.parts
        for when in _restrictions(part.times, today)
    ]
    free = {"type": "FLAT", "price": 0.0, "vat": float(prices.tax_percent), "step_size": 1}
    described: dict[str, Any] = {
        "currency": prices.currency,
        "elements": elements or [{"price_components": [free]}],
        "start_date_time": moment(valid_from),
    }
    if valid_until:
        described["end_date_time"] = moment(valid_until)
    minutes = prices.idle_free_minutes
    if minutes and any(part.kind == "idle" for part in prices.parts):
        # OCPI has no field for it.
        described["tariff_alt_text"] = [
            {
                "language": "en",
                "text": f"The first {minutes} minutes of standing without charging are free.",
            },
            {
                "language": "de",
                "text": f"Die ersten {minutes} Minuten Stehen ohne Laden sind frei.",
            },
        ]
    return described


def _component(part: Part, tax_percent: Decimal) -> dict[str, Any]:
    net = part.price * 100 / (100 + tax_percent)
    return {
        "type": DIMENSIONS[part.kind],
        "price": float(round(net, 4)),
        "vat": float(tax_percent),
        "step_size": 1,
    }


def _restrictions(times: Times, today: date) -> Iterator[dict[str, Any]]:
    """One or more that together are the same as the times, until the end of next year."""
    for season in _seasons(times, today):
        for clock in _clocks(times):
            days = {"day_of_week": [WEEKDAYS[day] for day in times.weekdays or []]}
            yield {**clock, **season, **(days if times.weekdays else {})}


def _clocks(times: Times) -> Iterator[dict[str, str]]:
    begins, ends = times.from_time, times.until_time
    if begins is None or ends is None:
        yield {}
    elif times.wraps_midnight and ends != MIDNIGHT:
        # In two, because then the day of the week and the season count after midnight, as ours do.
        yield {"start_time": f"{begins:%H:%M}", "end_time": "00:00"}
        yield {"start_time": "00:00", "end_time": f"{ends:%H:%M}"}
    else:
        yield {"start_time": f"{begins:%H:%M}", "end_time": f"{ends:%H:%M}"}


def _seasons(times: Times, today: date) -> Iterator[dict[str, str]]:
    first, last = times.from_day, times.until_day
    if first is None or last is None:
        yield {}
        return
    over = (last.month, last.day) < (first.month, first.day)
    for year in range(today.year - 1, today.year + 2):
        begins = _on(first, year)
        # The day after the last one.
        ends = _on(last, year + over, after=True)
        if ends > today and begins < ends:
            yield {"start_date": begins.isoformat(), "end_date": ends.isoformat()}


def _on(day: Day, year: int, *, after: bool = False) -> date:
    try:
        return date(year, day.month, day.day) + timedelta(days=after)
    except ValueError:
        # 29 February in another year.
        return date(year, 3, 1)


def card_id(organisation_id: UUID, number: str) -> UUID:
    """The same again if a card is deleted and added once more: partners only know the number."""
    return uuid5(organisation_id, number)


def card(
    organisation_id: UUID,
    party: tuple[str | None, str | None],
    issuer: str,
    number: str,
    *,
    valid: bool,
) -> dict[str, Any]:
    """One of our cards. Its label isn't theirs to know."""
    contract = b32encode(card_id(organisation_id, number).bytes)[:8].decode()
    return {
        "uid": number,
        "type": "RFID",
        "contract_id": f"{party[0]}-{party[1]}-C{contract}",
        "issuer": issuer[:64],
        "valid": valid,
        # They ask us each time, so that a card that is blocked here is blocked there at once.
        "whitelist": "ALLOWED_OFFLINE",
    }


def moment(at: datetime) -> str:
    return at.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def session(
    place: dict[str, Any],
    driver: dict[str, Any],
    evse: tuple[UUID, int],
    connector: int | None,
    begins: datetime,
    ends: datetime | None,
    kwh: Decimal,
    price: dict[str, Any],
) -> dict[str, Any]:
    """`price` is the currency, and what it costs so far if that is known."""
    station_id, number = evse
    location_id = UUID(place["location"]["id"])
    described = {
        **driver,
        "start_date_time": moment(begins),
        "kwh": float(round(kwh, 4)),
        "location_id": str(location_id),
        "evse_uid": str(evse_uid(station_id, location_id, number)),
        "connector_id": str(connector or 1),
        **price,
        "status": "ACTIVE",
    }
    if ends:
        described |= {"status": "COMPLETED", "end_date_time": moment(ends)}
    return described


def bill(
    session: dict[str, Any],
    session_id: UUID,
    place: dict[str, Any],
    evse: int,
    hours: Fraction,
    prices: Prices | None,
    tariff: dict[str, Any] | None,
    amounts: dict[PartKind, int],
    pieces: Sequence[Piece],
    zone: ZoneInfo,
) -> dict[str, Any]:
    """What OCPI calls a CDR, of a session that is over. The amounts are in hundredths, with the
    tax."""
    same = ("start_date_time", "end_date_time", "cdr_token", "auth_method", "currency")
    described = {
        **{name: session[name] for name in same},
        "session_id": str(session_id),
        "cdr_location": {
            **place["location"],
            "address": place["location"]["address"][:45],
            "evse_uid": session["evse_uid"],
            "evse_id": f"{place['number']}*{evse}",
            "connector_id": session["connector_id"],
            **_plug_of_bill(place),
        },
        "tariffs": [tariff] if tariff else [],
        "charging_periods": periods(prices, pieces, zone, tariff["id"] if tariff else None),
        "total_cost": session["total_cost"],
        "total_energy": session["kwh"],
        "total_time": _number(hours),
        "total_parking_time": _number(
            sum(
                (ratio(one.ends - one.begins, HOUR) for one in pieces if one.doing != "charging"),
                Fraction(),
            )
        ),
    }
    if "authorization_reference" in session:
        described["authorization_reference"] = session["authorization_reference"]
    totals: dict[PartKind, str] = {
        "start": "total_fixed_cost",
        "energy": "total_energy_cost",
        "charging": "total_time_cost",
        "idle": "total_parking_cost",
    }
    for kind, amount in amounts.items():
        percent = Fraction(prices.tax_percent) if prices else Fraction()
        described[totals[kind]] = {
            "excl_vat": _number(Fraction(amount) / (100 + percent)),
            "incl_vat": amount / 100,
        }
    return described


def _plug_of_bill(place: dict[str, Any]) -> dict[str, str]:
    connector = _connector(place["plug"], Decimal(place["kilowatts"]))
    return {f"connector_{name}": connector[name] for name in ("standard", "format", "power_type")}


def credit(bill_id: UUID, bill: dict[str, Any]) -> dict[str, Any]:
    """Takes a bill back."""
    return {
        **bill,
        "credit": True,
        "credit_reference_id": str(bill_id),
        "total_cost": {name: -amount for name, amount in bill["total_cost"].items()},
    }


def periods(
    prices: Prices | None, pieces: Sequence[Piece], zone: ZoneInfo, tariff_id: str | None
) -> list[dict[str, Any]]:
    """A new one begins whenever another price counts, so that partners come to the same result.

    Time that nobody pays for has no dimension: OCPI knows neither free minutes nor cars that have
    to wait for load management.
    """
    found: list[tuple[Any, datetime, dict[str, Fraction]]] = []

    def add(begins: datetime, kwh: Fraction, kind: PartKind | None, hours: Fraction) -> None:
        here = begins.astimezone(zone)
        counts = [prices.which(one, here) for one in ("energy", kind) if one] if prices else []
        if not found or found[-1][0] != (kind, counts):
            found.append(((kind, counts), begins, {"ENERGY": Fraction()}))
        volumes = found[-1][2]
        volumes["ENERGY"] += kwh
        if kind:
            name = DIMENSIONS[kind]
            volumes[name] = volumes.get(name, Fraction()) + hours

    free = timedelta(minutes=prices.idle_free_minutes if prices else 0)
    for piece in pieces:
        whole = piece.ends - piece.begins
        if not whole:
            add(piece.begins, piece.kwh, "charging", Fraction())
        for begins, ends in quarters(piece.begins, piece.ends):
            unpaid = min(free, ends - begins) if piece.doing == "idle" else timedelta()
            free -= unpaid
            if unpaid:
                add(begins, piece.kwh * ratio(unpaid, whole), None, Fraction())
                begins += unpaid
            if begins < ends:
                kind: PartKind | None = None if piece.doing == "waiting" else piece.doing
                length = ends - begins
                add(begins, piece.kwh * ratio(length, whole), kind, ratio(length, HOUR))
    return [
        {
            "start_date_time": moment(begins.astimezone(UTC)),
            "dimensions": [
                {"type": name, "volume": _number(volume)} for name, volume in volumes.items()
            ],
            **({"tariff_id": tariff_id} if tariff_id else {}),
        }
        for _, begins, volumes in found
    ]


def _number(exact: Fraction) -> float:
    return float(round(exact, 4))
