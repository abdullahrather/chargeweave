"""What a site takes from the grid, and whether that is too much."""

from chargeweave_simulator import city as module
from chargeweave_simulator.city import SCENARIO, Site, read
from chargeweave_simulator.grid import Grid, carried
from chargeweave_simulator.station import Limit, Settings, Station
from chargeweave_simulator.v16 import Talk16
from tests.test_limits import SMALL
from tests.test_station import car


def station(name: str) -> Station:
    return Station(name, Settings(power_w=22_080), Talk16)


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
    assert grid.overloads == [f"Office 1: 12.0 A on L{phase} of 10" for phase in (1, 2, 3)]
    assert grid.fullest == 1.2
    both = grid + Grid({"Office 2"}, 0.5, [])
    assert (both.watched, both.fullest, len(both.overloads)) == ({"Office 1", "Office 2"}, 1.2, 3)


def test_the_sites_of_the_city_have_a_limit() -> None:
    limits = {site.name: (site.grid_amps, site.station_amps) for site in read(SCENARIO).sites()}
    # Two stations with two charging points of 11 kW: half of 4 times 15.9 A.
    assert limits["Lindenhof 1"] == (32, 16)
    assert limits["Van depot 1"] == (112, 32)
