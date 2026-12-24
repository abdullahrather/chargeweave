"""What a past day would have cost."""

from collections.abc import Hashable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest

from chargeweave.optimising import ALL_PHASES, Battery
from chargeweave.prices import MARKET, QUARTER, midnight
from chargeweave.sharing import Circuit, Load
from chargeweave.what_if import Day, Visit, bill, replay, spread

from .test_balancing import Site, site

__all__ = ["site"]

# 16 A on three phases bring this much in a quarter of an hour.
KWH = 16 * 3 * 0.23 / 4
A, B = UUID(int=1), UUID(int=2)


def a_day(
    visits: Mapping[UUID, Visit],
    prices: list[float],
    amps: int = 63,
    net: list[float] | None = None,
    batteries: Mapping[UUID, Battery] | None = None,
) -> Day:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(amps)}
    nothing: list[list[Load]] = [[] for _ in prices]
    usage = net or [0.0] * len(prices)
    return Day(circuits, nothing, usage, prices, 0.05, visits, batteries or {})


def car(arrives: float, leaves: float, kwh: float) -> Visit:
    return Visit("main", ALL_PHASES, 16, arrives, leaves, kwh)


def test_a_plan_waits_for_the_cheap_quarters() -> None:
    # It should be ready three quarters before it leaves.
    day = a_day({A: car(0, 7, 2 * KWH)}, [0.3, 0.3, 0.1, 0.1, 0.05, 0.05, 0.05])
    assert replay(day, planned=False).euros == pytest.approx(2 * KWH * 0.3)
    planned = replay(day, planned=True)
    assert planned.euros == pytest.approx(2 * KWH * 0.1)
    assert planned.kwh == pytest.approx(2 * KWH)
    assert (planned.short, planned.lacked) == (0, 0)


def test_a_smaller_fuse_leaves_cars_short() -> None:
    visits = {A: car(0, 2, 2 * KWH), B: car(0, 2, 2 * KWH)}
    assert replay(a_day(visits, [0.2] * 3, amps=32), planned=False).short == 0
    small = replay(a_day(visits, [0.2] * 3, amps=16), planned=False)
    assert small.short == 2
    assert small.lacked == pytest.approx(2 * KWH)


def test_a_car_stays_as_long_as_it_did() -> None:
    # It comes in the middle of a quarter, begins with the next and leaves as much later.
    late = replay(a_day({A: car(0.5, 2.5, 2 * KWH)}, [0.2] * 4), planned=False)
    assert late.kwh == pytest.approx(2 * KWH)
    short = replay(a_day({A: car(0.5, 2, 2 * KWH)}, [0.2] * 4), planned=False)
    assert short.kwh == pytest.approx(1.5 * KWH)


def test_solar_power_costs_what_it_would_have_earned() -> None:
    day = a_day({}, [0.3, 0.3], net=[-4, 1])
    assert bill(day, [3, 0]) == pytest.approx(3 * 0.05)
    assert bill(day, [6, 0]) == pytest.approx(4 * 0.05 + 2 * 0.3)
    assert bill(day, [0, 2]) == pytest.approx(2 * 0.3)


def test_a_battery_carries_cheap_electricity_to_dear_hours() -> None:
    prices = [0.1] * 4 + [0.5] * 4
    battery = Battery("main", 16, 10, 0)
    visits = {A: car(4, 8, 4 * KWH)}
    without = replay(a_day(visits, prices), planned=True)
    with_it = replay(a_day(visits, prices, batteries={B: battery}), planned=True)
    assert without.battery_kwh == 0
    assert with_it.battery_kwh == pytest.approx(9.5, abs=0.1)
    assert with_it.euros < without.euros - 3
    assert replay(a_day(visits, prices, batteries={B: battery}), planned=False).battery_kwh == 0


def test_the_meter_says_when_energy_flowed() -> None:
    assert spread([(0.5, 1), (1.5, 3), (1.5, 3), (3, 6)], 3) == pytest.approx([1, 2, 2])
    assert spread([(-1, 0), (1, 4)], 3) == pytest.approx([2, 0, 0])


class Yesterday:
    """A site where electricity was cheap from noon to four, and one car came at eight."""

    def __init__(self, site: Site) -> None:
        self.site = site
        self.day = datetime.now(MARKET).date() - timedelta(days=1)
        self.begins = midnight(datetime.now(UTC), -1)
        for number in range(-96, 3 * 96):
            euros = 50 if 48 <= number < 64 else 250
            at = self.begins + number * QUARTER
            site.sql("INSERT INTO exchange_prices VALUES (:at, :euros)", at=at, euros=euros)
        site.station("a", amps=16)
        self.car(32, 72, 22)

    def car(self, arrives: float, leaves: float, kwh: float) -> None:
        """It charged with 11 kW from the start."""
        at = self.begins + arrives * QUARTER
        full = at + timedelta(hours=kwh / 11.04)
        self.site.sql(
            "WITH made AS (INSERT INTO charging_sessions (organisation_id, station_id,"
            " transaction_id, evse, started_at, ended_at) SELECT organisation_id, id,"
            " gen_random_uuid()::text, 1, :at, :leaves FROM stations WHERE name = 'a'"
            " RETURNING id, organisation_id)"
            " INSERT INTO meter_readings (organisation_id, session_id, at, energy_wh, power_w)"
            " SELECT organisation_id, id, seen, wh, 11040 FROM made,"
            " (VALUES (CAST(:at AS timestamptz), 1000), (:full, 1000 + :wh)) AS r (seen, wh)",
            at=at,
            leaves=self.begins + leaves * QUARTER,
            full=full,
            wh=round(kwh * 1000),
        )

    def ask(self, status: int = 200, **query: Any) -> Any:
        query = {"day": self.day.isoformat()} | query
        asked = "&".join(f"{name}={value}" for name, value in query.items())
        path = f"{self.site.base}/sites/{self.site.id}/what-if?{asked}"
        got, answer = self.site.api.call("GET", path, token=self.site.token)
        assert got == status, answer
        return answer


@pytest.fixture
def yesterday(site: Site) -> Yesterday:
    return Yesterday(site)


def test_yesterday_once_more(yesterday: Yesterday) -> None:
    answer = yesterday.ask()
    assert (answer["cars"], answer["left_out"]) == (1, 0)
    was, at_once, planned = answer["results"]
    assert [one["way"] for one in answer["results"]] == ["was", "at_once", "planned"]
    assert (was["euros"], at_once["euros"], planned["euros"]) == (5.5, 5.5, 1.1)
    assert (was["kwh"], planned["kwh"], planned["short"]) == (22, 22, 0)

    # With 6 A the cheap hours are too short for all of it.
    less = yesterday.ask(amps=6)["results"]
    assert less[0] == was
    assert less[2]["euros"] > planned["euros"]

    more = yesterday.ask(battery_kwh=20, battery_kw=10)["results"][2]
    assert more["short"] == 0
    assert yesterday.ask(battery_kwh=0)["results"][2] == planned


def test_what_the_building_took_leaves_less(yesterday: Yesterday) -> None:
    site = yesterday.site
    path = f"{site.base}/circuits/{site.circuit}/building"
    assert site.api.call("PUT", path, {"amps": 38}, site.token)[0] == 200
    # Half of that is expected where nothing was measured: 19 of 40 A.
    assert yesterday.ask()["results"][1]["short"] == 0
    for number in range(96):
        site.sql(
            "INSERT INTO building_quarters SELECT organisation_id, id, :at, 340, 3 FROM circuits",
            at=yesterday.begins + number * QUARTER,
        )
    # 38 A on each phase leave nothing for a car.
    assert yesterday.ask()["results"][1]["short"] == 1


def test_cars_that_say_too_little_are_left_out(yesterday: Yesterday) -> None:
    yesterday.car(40, 50, 5)
    yesterday.site.sql(
        "UPDATE charging_sessions SET ended_at = NULL WHERE id ="
        " (SELECT id FROM charging_sessions ORDER BY id DESC LIMIT 1)"
    )
    answer = yesterday.ask()
    assert (answer["cars"], answer["left_out"]) == (1, 1)
    yesterday.site.wire("a", None)
    answer = yesterday.ask()
    assert (answer["cars"], answer["left_out"], answer["results"]) == (0, 2, [])


def test_days_that_can_not_be_looked_at(yesterday: Yesterday) -> None:
    today: date = yesterday.day + timedelta(days=1)
    yesterday.ask(422, day=today.isoformat())
    yesterday.ask(422, day=(today - timedelta(days=9)).isoformat())
    yesterday.site.sql("DELETE FROM exchange_prices")
    assert yesterday.ask(409)["code"] == "no_prices"
