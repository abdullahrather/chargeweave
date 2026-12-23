"""Meter values, which OCPP 1.6 and 2.0.1 report almost alike, with everything optional."""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

ENERGY = "Energy.Active.Import.Register"
POWER = "Power.Active.Import"
SOC = "SoC"


@dataclass(frozen=True)
class Reading:
    """What the meter said at one moment. None is what it didn't say."""

    at: datetime
    energy_wh: Decimal | None = None
    power_w: Decimal | None = None
    soc: Decimal | None = None
    # Whether the station says this is the meter at the start or at the end of a session.
    moment: Literal["begin", "end"] | None = None


def parse_time(text: str) -> datetime:
    """The time in a message. Some stations leave out the zone; OCPP asks for UTC."""
    at = datetime.fromisoformat(text)
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def readings(meter_values: Iterable[dict[str, Any]]) -> list[Reading]:
    """The readings in a message, oldest first."""
    return sorted((_reading(value) for value in meter_values), key=lambda reading: reading.at)


def _reading(meter_value: dict[str, Any]) -> Reading:
    reading = Reading(parse_time(meter_value["timestamp"]))
    samples = meter_value["sampled_value"]
    return replace(
        reading,
        energy_wh=_total(samples, ENERGY),
        power_w=_total(samples, POWER),
        soc=_total(samples, SOC),
        moment=_moment(samples),
    )


def _moment(samples: list[dict[str, Any]]) -> Literal["begin", "end"] | None:
    contexts = {sample.get("context") for sample in samples}
    if "Transaction.Begin" in contexts:
        return "begin"
    return "end" if "Transaction.End" in contexts else None


def _total(samples: list[dict[str, Any]], measurand: str) -> Decimal | None:
    """The value for all phases together: as reported, or added up from the single phases."""
    phases = Decimal(0)
    seen = False
    for sample in samples:
        if sample.get("measurand", ENERGY) != measurand:
            continue
        # The meter is where the cable leaves the station. Only the car knows its battery.
        if measurand != SOC and sample.get("location", "Outlet") != "Outlet":
            continue
        value = _value(sample)
        if value is None:
            continue
        if "phase" not in sample:
            return value
        phases += value
        seen = True
    return phases if seen else None


def _value(sample: dict[str, Any]) -> Decimal | None:
    if sample.get("format") == "SignedData":
        return None
    try:
        value = Decimal(str(sample["value"]))
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    # 1.6 has a unit, 2.0.1 a unit and a power of ten.
    measure = sample.get("unit_of_measure", {})
    unit = sample.get("unit") or measure.get("unit", "")
    exponent = measure.get("multiplier", 0) + (3 if unit in {"kWh", "kW"} else 0)
    return value.scaleb(exponent) if abs(exponent) <= 9 else None
