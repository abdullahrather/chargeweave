"""Compares the rules on whole weeks at every site, and prints what they cost."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date, timedelta
from functools import partial

from chargeweave_simulator.city import SCENARIO, read

from chargeweave_bench.prices import JUDGED, TUNING, Prices
from chargeweave_bench.week import RULES, SOLAR_RULES, Result, Settings, Week

# Cars stay long enough there to wait for a better price. Fast chargers are left out: their
# guests leave when they have enough.
PLACES = {"Lindenhof": "Homes", "Office park": "Offices", "Van depot": "Depots"}
# For the grid, taxes and everything else that is paid for each kWh, as an example.
ON_TOP = 0.15


def one(seed: int, settings: Settings, solar: bool, job: tuple[str, str, date]) -> Result:
    rule, name, monday = job
    city = replace(read(SCENARIO), seed=seed)
    [site] = [site for site in city.sites() if site.name == name]
    rules = SOLAR_RULES if solar else RULES
    return Week(city, site, monday, Prices.read(), settings, solar).run(rules[rule])


def compare(
    weeks: list[date], seed: int, settings: Settings, solar: bool
) -> dict[tuple[str, str, date], Result]:
    names = [site.name for site in read(SCENARIO).sites() if site.solar_kw or not solar]
    jobs = [
        (rule, name, monday)
        for monday in weeks
        for name in names
        if name.rpartition(" ")[0] in PLACES
        for rule in (SOLAR_RULES if solar else RULES)
    ]
    with ProcessPoolExecutor() as pool:
        return dict(zip(jobs, pool.map(partial(one, seed, settings, solar), jobs), strict=True))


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
            )
            + f"  same energy{same:>10,.2f} EUR {same / base_same - 1:>6.1%}"
            f"  short {result.short:>4} ({result.lacked:,.0f} kWh)"
            f"  starts {result.starts / result.cars:>4.1f}  too much {result.too_much}"
        )
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(prog="chargeweave-bench", description=__doc__)
    parser.add_argument("--judge", action="store_true", help="the weeks that weren't tuned on")
    parser.add_argument("--solar", action="store_true", help="sites with panels on the roof")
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
    results = compare(weeks, seed, settings, arguments.solar)
    on_top = 0 if arguments.solar else ON_TOP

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
            for rule in (SOLAR_RULES if arguments.solar else RULES)
        }

    for place, title in PLACES.items():
        if found := {rule: one for rule, one in total(place).items() if one.cars}:
            print(*table(title, found, on_top), sep="\n")
    for week in weeks:
        print(*table(f"Week of {week}", total(week=week), on_top), sep="\n")
    print(*table("Together", total(), on_top), sep="\n")


if __name__ == "__main__":
    main()
