from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from chargeweave.gateway.meter import Reading, parse_time, readings

AT = "2026-12-23T10:00:00Z"


def energy(*samples: dict[str, Any]) -> Decimal | None:
    [reading] = readings([{"timestamp": AT, "sampled_value": list(samples)}])
    return reading.energy_wh


@pytest.mark.parametrize(
    ("samples", "want"),
    [
        ([{"value": "1200"}], "1200"),
        ([{"value": "1.234", "unit": "kWh"}], "1234"),
        ([{"value": 1.234, "unit_of_measure": {"unit": "kWh"}}], "1234"),
        ([{"value": 12, "unit_of_measure": {"unit": "Wh", "multiplier": 2}}], "1200"),
        # Three phases without a total, and with one.
        ([{"value": "1", "phase": "L1"}, {"value": "2", "phase": "L2"}], "3"),
        ([{"value": "1", "phase": "L1"}, {"value": "5"}], "5"),
        # Not the meter's own number.
        ([{"value": "AF03", "format": "SignedData"}], None),
        ([{"value": "7", "location": "Inlet"}], None),
        ([{"value": "7", "measurand": "Voltage"}], None),
        ([{"value": "oops"}], None),
        ([{"value": "NaN"}], None),
        ([{"value": 1, "unit_of_measure": {"multiplier": 999999}}], None),
    ],
)
def test_the_energy_in_a_meter_value(samples: list[dict[str, Any]], want: str | None) -> None:
    assert energy(*samples) == (Decimal(want) if want else None)


def test_power_battery_and_order() -> None:
    first, second = readings(
        [
            {
                "timestamp": "2026-12-23T10:01:00Z",
                "sampled_value": [
                    {"value": "11", "unit": "kW", "measurand": "Power.Active.Import"},
                    {"value": "40", "measurand": "SoC", "location": "EV"},
                ],
            },
            {"timestamp": AT, "sampled_value": [{"value": "5"}]},
        ]
    )
    assert first == Reading(parse_time(AT), energy_wh=Decimal(5))
    assert (second.energy_wh, second.power_w, second.soc) == (None, Decimal(11000), Decimal(40))


def test_a_time_without_a_zone_is_utc() -> None:
    assert parse_time("2026-12-23T10:00:00") == datetime(2026, 12, 23, 10, tzinfo=UTC)
    assert parse_time("2026-12-23T11:00:00.5+01:00").astimezone(UTC).hour == 10
