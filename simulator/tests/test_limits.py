"""Stations and cars follow the limits that the server sets."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from chargeweave_simulator.car import Car, Model
from chargeweave_simulator.station import Settings, Station, Talk
from chargeweave_simulator.v16 import Talk16
from chargeweave_simulator.v21 import Talk21
from chargeweave_simulator.v201 import Talk201
from tests.server import Server
from tests.test_station import car, play

VERSIONS = pytest.mark.parametrize("version", [Talk16, Talk201, Talk21])
SMALL = Car(Model("Small", 50_000, 7_400, ((0, 50_000), (100, 50_000))), soc=10)
QUICK = Settings(meter_seconds=0.02)


def set_limit(
    server: Server, amps: float, *, level: int = 0, until: datetime | None = None, unit: str = "A"
) -> Any:
    schedule: dict[str, Any] = {
        "chargingRateUnit": unit,
        "startSchedule": "2026-12-23T10:00:00Z",
        "chargingSchedulePeriod": [{"startPeriod": 0, "limit": amps}],
    }
    profile: dict[str, Any] = {
        "stackLevel": level,
        "chargingProfilePurpose": "TxDefaultProfile",
        "chargingProfileKind": "Absolute",
    }
    if until:
        profile["validTo"] = until.isoformat()
    if server.protocol == "ocpp1.6":
        profile |= {"chargingProfileId": 10 + level, "chargingSchedule": schedule}
        return server.tell("SetChargingProfile", connectorId=1, csChargingProfiles=profile)
    profile |= {"id": 10 + level, "chargingSchedule": [schedule | {"id": 1}]}
    return server.tell("SetChargingProfile", evseId=1, chargingProfile=profile)


def test_what_a_car_takes_from_each_phase() -> None:
    ac, fast = Settings(power_w=22_080), Settings(power_w=150_000)
    assert ac.amps == pytest.approx(32)
    assert (ac.offer(car()), ac.offer(car(), 10)) == pytest.approx((22_080, 6_900))
    assert ac.offer(car(), 5.9) == 0, "a car takes 6 A or nothing"
    assert ac.taken(car(), 6_900) == pytest.approx((10, 10, 10))
    # One phase is all that a small car uses, whatever the station has.
    assert (ac.offer(SMALL), ac.offer(SMALL, 10)) == pytest.approx((7_360, 2_300))
    assert ac.taken(SMALL, 2_300) == pytest.approx((10, 0, 0))
    # A fast charger is always on all phases, and loses a little on the way.
    assert fast.offer(car(), 100) == pytest.approx(100 * 3 * 230 * 0.95)
    assert fast.taken(car(), fast.offer(car(), 100)) == pytest.approx((100, 100, 100))
    small = Settings(power_w=3_680)
    assert (small.amps, small.phases, small.offer(car())) == (16, 1, 3_680)


@VERSIONS
def test_a_car_gets_what_the_limit_leaves(version: type[Talk]) -> None:
    async def scenario(server: Server, station: Station) -> None:
        point = station.points[0]
        station.plug_in(1, car())
        station.start(1, "04A1")
        assert station.amps(point)[0] == pytest.approx(11_000 / 690)
        assert (await set_limit(server, 10))["status"] == "Accepted"
        assert station.amps(point) == pytest.approx((10, 10, 10))
        # Too little for any car: it waits, and goes on later.
        assert (await set_limit(server, 0))["status"] == "Accepted"
        assert (station.amps(point), point.status) == ((0, 0, 0), "suspended_by_station")
        await set_limit(server, 8)
        assert station.amps(point) == pytest.approx((8, 8, 8))
        assert point.status == "charging"

        said = "MeterValues" if version is Talk16 else "TransactionEvent"
        while True:
            values = (await server.heard(said, lambda heard: "meterValue" in heard))["meterValue"]
            now = {
                sample["phase"]: float(sample["value"])
                for sample in values[0]["sampledValue"]
                if sample["measurand"] == "Current.Import"
            }
            if now["L1"] == 8:
                break
        assert now == {"L1": 8, "L2": 8, "L3": 8}

    play(version, scenario, Settings(meter_seconds=0.02))


@VERSIONS
def test_the_higher_level_counts_until_it_runs_out(version: type[Talk]) -> None:
    async def scenario(server: Server, station: Station) -> None:
        point = station.points[0]
        station.plug_in(1, car())
        station.start(1, "04A1")
        # Its clock goes by what the server says when it connects.
        await server.heard("StatusNotification")
        soon = station.clock.now() + timedelta(seconds=0.5)
        await set_limit(server, 14, level=1, until=soon)
        await set_limit(server, 6)
        assert station.amps(point)[0] == pytest.approx(14)
        # Without a connection too, and for the next car.
        assert server.connection
        await server.connection.close()
        station.unplug(1)
        station.plug_in(1, car())
        station.start(1, "04A1")
        assert station.amps(point)[0] == pytest.approx(14)
        await asyncio.sleep(0.6)
        assert station.amps(point)[0] == pytest.approx(6)

    play(version, scenario, QUICK)


@VERSIONS
def test_a_limit_can_be_taken_away(version: type[Talk]) -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.plug_in(1, car())
        station.start(1, "04A1")
        await set_limit(server, 6)
        name = "id" if version is Talk16 else "chargingProfileId"
        assert (await server.tell("ClearChargingProfile", **{name: 99}))["status"] == "Unknown"
        assert (await server.tell("ClearChargingProfile", **{name: 10}))["status"] == "Accepted"
        assert station.amps(station.points[0])[0] == pytest.approx(11_000 / 690)

    play(version, scenario, QUICK)


@VERSIONS
def test_a_station_may_take_watts_or_nothing(version: type[Talk]) -> None:
    async def watts(server: Server, station: Station) -> None:
        station.plug_in(1, car())
        station.start(1, "04A1")
        assert (await set_limit(server, 10))["status"] == "Rejected"
        assert (await set_limit(server, 6_900, unit="W"))["status"] == "Accepted"
        assert station.amps(station.points[0])[0] == pytest.approx(10)

    async def nothing(server: Server, station: Station) -> None:
        assert (await set_limit(server, 10)) == "NotSupported"

    play(version, watts, Settings(meter_seconds=0.02, limits_in="W"))
    play(version, nothing, Settings(meter_seconds=0.02, limits_in=None))


def test_energy_before_a_limit_counts_at_the_old_power() -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.plug_in(1, car(soc=10))
        station.start(1, "04A1")
        started = datetime.now(UTC)
        await asyncio.sleep(0.5)
        await set_limit(server, 0)
        seconds = (datetime.now(UTC) - started).total_seconds()
        # The meter would only have been read after a minute.
        want = 11_000 * seconds * 100 / 3600
        assert station.points[0].meter_wh == pytest.approx(want, rel=0.1)

    play(Talk16, scenario, Settings(meter_seconds=60, speed=100))
