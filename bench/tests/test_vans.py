"""Vans with timetables, and the least that they had to lack."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from chargeweave_simulator.city import SCENARIO, read

from chargeweave_bench.hindsight import Night, least_missing
from chargeweave_bench.prices import TUNING, Prices
from chargeweave_bench.week import VAN_RULES, Week

CITY = read(SCENARIO)
[DEPOT, _] = [site for site in CITY.sites() if site.vans]
PRICES = Prices.read()
EVENING = datetime(2026, 5, 4, 18, tzinfo=UTC)
HOUR = timedelta(hours=1)


def test_the_least_that_is_missing() -> None:
    def least(*nights: Night, grid: float = 10) -> float:
        return least_missing(list(nights), HOUR / 12, 10, grid)

    long, short = Night(EVENING, EVENING + 10 * HOUR, 80), Night(EVENING, EVENING + 2 * HOUR, 20)
    # 100 kWh in ten hours with 10 kW, if the one that leaves first comes first.
    assert least(long, short) == pytest.approx(0, abs=1e-6)
    assert least(long, replace(short, kwh=25)) == pytest.approx(5)
    assert least(long, short, grid=9) == pytest.approx(10)
    # Another night doesn't help.
    later = Night(EVENING + 24 * HOUR, EVENING + 25 * HOUR, 30)
    assert least(later, grid=100) == pytest.approx(20)
    assert least() == 0


def test_every_van_is_ready_and_pays_less_for_it() -> None:
    week = Week(CITY, DEPOT, TUNING[0], PRICES, vans=True)
    found = {rule: week.run(VAN_RULES[rule], days=3) for rule in ("equal", "optimised")}
    equal, optimised = found["equal"], found["optimised"]
    assert equal.cars == optimised.cars == 3 * len(DEPOT.stations)
    assert equal.short == optimised.short == optimised.too_much == 0
    assert optimised.kwh == pytest.approx(equal.kwh, rel=0.02)
    assert optimised.euros < 0.9 * equal.euros


def test_what_is_too_little_for_all_is_shared_well() -> None:
    narrow = replace(DEPOT, grid_amps=32)
    week = Week(CITY, narrow, TUNING[0], PRICES, vans=True)
    found = {rule: week.run(VAN_RULES[rule], days=3) for rule in ("cheapest", "optimised")}
    for result in found.values():
        assert 0 < result.least < result.lacked
        assert result.too_much == 0
    assert found["optimised"].lacked < found["cheapest"].lacked / 2
