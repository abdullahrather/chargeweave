"""What a site takes from the grid, and whether that is too much."""

from collections import Counter
from datetime import datetime, timedelta
from typing import Any, cast

from chargeweave_simulator import city as module
from chargeweave_simulator.building import taken
from chargeweave_simulator.check import Result
from chargeweave_simulator.city import SCENARIO, Site, read
from chargeweave_simulator.grid import SURGE, Grid, carried
from chargeweave_simulator.station import Limit, Settings, Station
from chargeweave_simulator.v16 import Talk16
from tests.test_limits import SMALL
from tests.test_station import car


def station(name: str) -> Station:
    made = Station(name, Settings(power_w=22_080), Talk16)
    made._connection = cast(Any, "connected")
    return made


def test_the_stations_are_connected_in_turn() -> None:
    """The first with its L1 on L1, the second with its L1 on L2."""
    one, two, three = station("1"), station("2"), station("3")
    for each in (one, two, three):
        each.points[0].car = SMALL
        each.start(1, "04A1")
    one.points[1].car = car()
    one.start(2, "04A1")
    assert {phase: round(amps, 1) for phase, amps in carried([one, two]).items()} == {
        "L1": 47.9,
        "L2": 47.9,
        "L3": 15.9,
    }
    assert {phase: round(amps, 1) for phase, amps in carried([two, three]).items()} == {
        "L1": 32,
        "L2": 32,
        "L3": 0,
    }


def test_too_much_is_noticed_once_the_stations_have_limits() -> None:
    one = station("1")
    one.points[0].car = car()
    one.start(1, "04A1")
    site = Site("Office 1", module.KINDS["work"], "", 0, 0, ["1"], 2, grid_amps=10)
    grid = Grid()
    grid.look(site, [one])
    assert (grid.watched, grid.overloads) == (set(), [])
    for evse in (1, 2):
        one.set_limit(evse, 0, Limit(evse, 12, None))
    grid.look(site, [one])
    assert [(one.phase, one.amps, one.seconds) for one in grid.overloads] == [
        (f"L{phase}", 12, 1) for phase in (1, 2, 3)
    ]
    grid.look(site, [one])
    assert [one.seconds for one in grid.overloads] == [2, 2, 2], "still the same time"
    assert grid.fullest == 1.2
    both = grid + Grid({"Office 2"}, 0.5)
    assert (both.watched, both.fullest, len(both.overloads)) == ({"Office 1", "Office 2"}, 1.2, 3)


def test_the_sites_of_the_city_have_a_limit() -> None:
    limits = {site.name: (site.grid_amps, site.station_amps) for site in read(SCENARIO).sites()}
    # Two stations with two charging points of 11 kW: half of 4 times 15.9 A.
    assert limits["Lindenhof 1"] == (32, 16)
    assert limits["Van depot 1"] == (112, 32)


def test_cars_may_take_a_moment_to_make_room_for_the_building() -> None:
    one = station("1")
    one.points[0].car = car()
    one.start(1, "04A1")
    for evse in (1, 2):
        one.set_limit(evse, 0, Limit(evse, 12, None))
    site = Site("Office 1", module.KINDS["work"], "", 0, 0, ["1"], 2, 20, building_amps=10)
    grid = Grid()
    grid.look(site, [one], (8, 0, 0))
    assert (grid.fullest, grid.surge) == (1, 0)
    for _ in range(SURGE):
        grid.look(site, [one], (9, 0, 0))
    assert (grid.overloads, grid.fullest, grid.surge) == ([], 1, SURGE)
    grid.look(site, [one], (9, 0, 0))
    [overload] = grid.overloads
    assert str(overload).startswith("Office 1: up to 21.0 A on L1 of 20, for 31 s from ")
    grid.look(site, [one], (8, 0, 0))
    grid.look(site, [one], (9, 0, 0))
    assert len(grid.overloads) == 1
    assert (grid + Grid(surge=40)).surge == 40


def test_it_says_whether_the_cars_could_have_been_told() -> None:
    one = station("1")
    one.points[0].car = car()
    one.start(1, "04A1")
    for evse in (1, 2):
        one.set_limit(evse, 0, Limit(evse, 12, None))
    site = Site("Office 1", module.KINDS["work"], "", 0, 0, ["1"], 2, 20, building_amps=10)

    def report(grid: Grid) -> str:
        return Result(1, 1, 1, 0, 0, Counter(), [], grid).report

    grid = Grid()
    one._connection = None
    grid.look(site, [one], (9, 0, 0))
    one._connection = cast(Any, "connected")
    for _ in range(SURGE):
        grid.look(site, [one], (9, 0, 0))
    assert [overload.cut_off for overload in grid.overloads] == [True]
    assert "With everything connected, the fullest phase carried 60.0% of its limit, and never" in (
        report(grid)
    )
    assert "too much at 1 sites, 1 times: up to 105.0%, and for 31 seconds at most" in report(grid)

    grid.look(site, [one], (0, 0, 0))
    grid.unheard.add("Office 1")
    for _ in range(SURGE + 1):
        grid.look(site, [one], (0, 9, 0))
    assert [overload.cut_off for overload in grid.overloads] == [True, True]

    grid.unheard.clear()
    grid.look(site, [one], (0, 0, 0))
    for _ in range(SURGE + 1):
        grid.look(site, [one], (9, 0, 0))
    assert [overload.cut_off for overload in grid.overloads] == [True, True, False]
    assert "carried 105.0% of its limit, and it was too much at 1 sites, 1 times." in report(grid)


def test_a_building_takes_no_more_than_it_can() -> None:
    city = read(SCENARIO)
    site = next(site for site in city.sites() if site.name == "Office park 1")
    assert site.grid_amps
    assert site.building_amps == round(0.4 * site.grid_amps)
    noon = datetime(2027, 1, 8, 12, tzinfo=city.timezone)
    day = [taken(city, site, noon + timedelta(minutes=minutes)) for minutes in range(0, 180, 3)]
    night = [taken(city, site, noon + timedelta(hours=12, minutes=m)) for m in range(0, 180, 3)]
    assert max(map(max, day)) > 0.9 * site.building_amps
    assert all(0 < amps <= site.building_amps for phases in day for amps in phases)
    assert max(map(max, night)) <= 0.3 * site.building_amps + 0.05


def test_buildings_switch_every_three_minutes_but_not_all_at_once() -> None:
    city = read(SCENARIO)
    noon = datetime(2027, 1, 8, 12, tzinfo=city.timezone)
    seconds = [noon + timedelta(seconds=second) for second in range(181)]
    switched = set()
    for site in [site for site in city.sites() if site.building_amps]:
        amps = [taken(city, site, at) for at in seconds]
        [at] = [at for at in range(180) if amps[at] != amps[at + 1]]
        switched.add(at)
    assert len(switched) > 5
