"""The comparison itself: that it is fair, and that cars get what the rules say."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest
from chargeweave.prices import QUARTER
from chargeweave_simulator.city import SCENARIO, Site, read

from chargeweave_bench.prices import HERE, JUDGED, TUNING, Prices
from chargeweave_bench.week import BATTERY_RULES, RULES, SOLAR_RULES, Week

CITY = read(SCENARIO)
PRICES = Prices.read()


def site(name: str) -> Site:
    [found] = [site for site in CITY.sites() if site.name == name]
    return found


def test_there_is_a_price_for_every_quarter_of_the_weeks() -> None:
    for monday in TUNING + JUDGED:
        at = datetime.combine(monday, datetime.min.time(), HERE).astimezone(UTC)
        for number in range(8 * 96):
            assert -1 < PRICES.at(at + number * QUARTER) < 2
    assert not set(TUNING) & set(JUDGED)
    # As on smard.de.
    assert PRICES.at(datetime(2026, 1, 10, 23, 7, tzinfo=UTC)) == 0.1082


def test_nobody_knows_prices_before_they_are_published() -> None:
    changed = Prices(
        {
            at: price + (9 if at.astimezone(HERE).date() == date(2026, 5, 6) else 0)
            for at, price in PRICES._known.items()
        }
    )
    before = datetime(2026, 5, 5, 12, 59, tzinfo=HERE)
    assert changed.expected(before, 96) == PRICES.expected(before, 96)
    after = before + timedelta(minutes=1)
    assert max(changed.expected(after, 96)) > 9 > max(PRICES.expected(after, 96))
    assert PRICES.expected(after, 2) == [PRICES.at(after), PRICES.at(after + QUARTER)]


@pytest.mark.parametrize("name", ["Office park 1", "Van depot 1"])
def test_waiting_for_better_prices_pays_and_nobody_goes_short_for_it(name: str) -> None:
    week = Week(CITY, site(name), TUNING[0], PRICES)
    found = {rule: week.run(RULES[rule], days=2) for rule in ("equal", "optimised")}
    equal, optimised = found["equal"], found["optimised"]
    assert equal.cars == optimised.cars > 10
    assert optimised.euros / optimised.kwh < 0.97 * equal.euros / equal.kwh
    assert optimised.kwh > 0.98 * equal.kwh
    assert equal.too_much == optimised.too_much == 0


def test_with_room_for_everyone_all_rules_give_the_same_energy() -> None:
    wide = replace(site("Van depot 1"), grid_amps=1000)
    week = Week(CITY, wide, TUNING[0], PRICES)
    kwh = [week.run(RULES[rule], days=1).kwh for rule in ("equal", "cheapest", "optimised")]
    assert kwh == pytest.approx([kwh[0]] * len(kwh), rel=0.02)


def test_cars_use_the_roof_when_the_planner_knows_of_it() -> None:
    week = Week(CITY, site("Office park 1"), TUNING[2], PRICES, solar=True)
    found = {rule: week.run(SOLAR_RULES[rule], days=3) for rule in ("roofless", "optimised")}
    roofless, optimised = found["roofless"], found["optimised"]
    assert 0 < roofless.own < optimised.own < optimised.kwh
    assert optimised.euros < roofless.euros
    assert optimised.kwh == pytest.approx(roofless.kwh, rel=0.02)
    assert optimised.too_much == 0
    # Without panels there is nothing to use.
    dark = replace(week, site=replace(week.site, solar_kw=0), _took={})
    assert dark.run(RULES["optimised"], days=1).own == 0


def test_a_battery_saves_money_and_no_circuit_carries_more_for_it() -> None:
    week = Week(CITY, site("Office park 1"), TUNING[2], PRICES, solar=True, battery=True)
    found = {rule: week.run(BATTERY_RULES[rule], days=3) for rule in ("unused", "optimised")}
    unused, optimised = found["unused"], found["optimised"]
    assert unused.stored == 0 < optimised.stored
    assert optimised.euros < unused.euros
    assert optimised.kwh == pytest.approx(unused.kwh, rel=0.02)
    assert optimised.too_much == 0
