"""How OCPI 2.2.1 describes our sites, charging points and prices.

Plain functions without a database. What OCPI wants to know and nobody has told us is assumed, and
says so here. https://github.com/ocpi/ocpi
"""

from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, StringConstraints

from chargeweave.pricing import Day, Part, Prices, Times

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


def moment(at: datetime) -> str:
    return at.isoformat(timespec="milliseconds").replace("+00:00", "Z")
