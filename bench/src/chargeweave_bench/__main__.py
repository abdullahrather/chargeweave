"""Compares the rules on whole weeks at every site, and prints what they cost."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from functools import partial

from chargeweave_simulator.city import SCENARIO, read

from chargeweave_bench.prices import JUDGED, TUNING, Prices
from chargeweave_bench.week import (
    BATTERY_RULES,
    RULES,
    SOLAR_RULES,
    VAN_RULES,
    Result,
    Rule,
    Settings,
    Week,
)

# Cars stay long enough there to wait for a better price. Fast chargers are left out: their
# guests leave when they have enough.
PLACES = {"Lindenhof": "Homes", "Office park": "Offices", "Van depot": "Depots"}
# For the grid, taxes and everything else that is paid for each kWh, as an example.
ON_TOP = 0.15
# What is compared besides the plain sites, where nothing but the price at the exchange counts.
MORE: dict[str | None, dict[str, Rule]] = {
    None: RULES,
    "solar": SOLAR_RULES,
    "battery": BATTERY_RULES,
}
# What a depot may take from the grid, in percent of what all its charging points could take. The
# first is what the city has.
CONNECTIONS = (35, 20, 15, 12, 10)


def night_shift(seed: int, settings: Settings, job: tuple[int, str, str, date]) -> Result:
    percent, rule, name, monday = job
    city = replace(read(SCENARIO), seed=seed)
    [site] = [site for site in city.sites() if site.name == name]
    points = len(site.stations) * site.points
    site = replace(site, grid_amps=round(points * site.station_amps * percent / 100))
    week = Week(city, site, monday, Prices.read(), settings, vans=True)
    return week.run(VAN_RULES[rule])


def compare_vans(weeks: list[date], seed: int, settings: Settings) -> list[str]:
    """Which vans are ready when their timetable says so, with ever smaller connections."""
    names = [site.name for site in read(SCENARIO).sites() if site.vans]
    jobs = [
        (percent, rule, name, monday)
        for percent in CONNECTIONS
        for rule in VAN_RULES
        for name in names
        for monday in weeks
    ]
    with ProcessPoolExecutor() as pool:
        found = list(zip(jobs, pool.map(partial(night_shift, seed, settings), jobs), strict=True))
    lines = []
    for percent in CONNECTIONS:
        lines.append(f"{percent} % of what all could take at once")
        for rule in VAN_RULES:
            each = [result for job, result in found if job[:2] == (percent, rule)]
            result = sum(each, Result())
            # The most that one depot lacked in a week more than it had to.
            worst = max(one.lacked - one.least for one in each)
            lines.append(
                f"  {rule:<10}{result.cars:>5} departures  short {result.short:>4}"
                f"  missing {result.lacked:>7,.1f} kWh  at least {result.least:>7,.1f} kWh"
                f"  worst week {worst:>6,.1f} kWh more"
                f"  {result.euros / result.kwh * 100:>6.2f} ct/kWh"
                f"  starts {result.starts / result.cars:>4.1f}  too much {result.too_much}"
            )
    return lines


def one(seed: int, settings: Settings, more: str | None, job: tuple[str, str, date]) -> Result:
    rule, name, monday = job
    city = replace(read(SCENARIO), seed=seed)
    [site] = [site for site in city.sites() if site.name == name]
    # Where there is a battery, the roof counts too.
    solar, battery = more is not None, more == "battery"
    week = Week(city, site, monday, Prices.read(), settings, solar, battery)
    return week.run(MORE[more][rule])


def compare(
    weeks: list[date], seed: int, settings: Settings, more: str | None
) -> dict[tuple[str, str, date], Result]:
    names = [
        site.name
        for site in read(SCENARIO).sites()
        if more is None or (site.solar_kw if more == "solar" else site.battery)
    ]
    jobs = [
        (rule, name, monday)
        for monday in weeks
        for name in names
        if name.rpartition(" ")[0] in PLACES
        for rule in MORE[more]
    ]
    with ProcessPoolExecutor() as pool:
        return dict(zip(jobs, pool.map(partial(one, seed, settings, more), jobs), strict=True))


def table(title: str, results: dict[str, Result], on_top: float) -> list[str]:
    base = results["equal"]
    usual = base.euros / base.kwh
    lines = [f"{title}: {base.cars} cars"]
    for rule, result in results.items():
        cost = result.euros / result.kwh
        # What cars lack they have to charge elsewhere, at the usual price.
        same, base_same = (one.euros + one.lacked * usual for one in (result, base))
        lines.append(
            f"  {rule:<10}{result.kwh:>8,.0f} kWh{result.euros:>10,.2f} EUR"
            f"{cost * 100:>7.2f} ct/kWh {cost / usual - 1:>6.1%}"
            + (
                f"  with {on_top * 100:.0f} ct on top"
                f" {(cost + on_top) / (usual + on_top) - 1:>6.1%}"
                if on_top
                else f"  from the roof {result.own / result.kwh:>4.0%}"
                f"  from the battery {result.stored:>6,.0f} kWh"
            )
            + f"  same energy{same:>10,.2f} EUR {same / base_same - 1:>6.1%}"
            f"  short {result.short:>4} ({result.lacked:,.0f} kWh)"
            f"  starts {result.starts / result.cars:>4.1f}  too much {result.too_much}"
        )
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(prog="chargeweave-bench", description=__doc__)
    parser.add_argument("--judge", action="store_true", help="the weeks that weren't tuned on")
    parser.add_argument(
        "--more",
        choices=["solar", "battery", "vans"],
        help="only sites that have that; vans have timetables and come back every evening",
    )
    parser.add_argument("--optimised", type=int, help="minutes of reserve", metavar="MINUTES")
    parser.add_argument("--cheapest", type=int, help="the same", metavar="MINUTES")
    parser.add_argument("--building", type=float, help="share of its most that it will take")
    arguments = parser.parse_args()
    settings = Settings()
    if arguments.optimised is not None:
        settings = replace(settings, optimised=timedelta(minutes=arguments.optimised))
    if arguments.cheapest is not None:
        settings = replace(settings, cheapest=timedelta(minutes=arguments.cheapest))
    if arguments.building is not None:
        settings = replace(settings, building=arguments.building)
    weeks, seed = (JUDGED, 2) if arguments.judge else (TUNING, 1)
    if arguments.more == "vans":
        print(*compare_vans(weeks, seed, settings), sep="\n")
        return
    results = compare(weeks, seed, settings, arguments.more)
    on_top = 0 if arguments.more else ON_TOP

    def total(place: str | None = None, week: date | None = None) -> dict[str, Result]:
        return {
            rule: sum(
                (
                    result
                    for (by, name, monday), result in results.items()
                    if by == rule
                    and (place is None or name.startswith(place))
                    and (week is None or monday == week)
                ),
                Result(),
            )
            for rule in MORE[arguments.more]
        }

    for place, title in PLACES.items():
        if found := {rule: one for rule, one in total(place).items() if one.cars}:
            print(*table(title, found, on_top), sep="\n")
    for week in weeks:
        print(*table(f"Week of {week}", total(week=week), on_top), sep="\n")
    print(*table("Together", total(), on_top), sep="\n")


if __name__ == "__main__":
    main()
