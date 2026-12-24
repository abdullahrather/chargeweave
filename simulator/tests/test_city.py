import asyncio
from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from itertools import islice, pairwise
from pathlib import Path
from typing import Any

import pytest

from chargeweave_simulator.api import Api
from chargeweave_simulator.city import KINDS, SCENARIO, Added, live, read
from chargeweave_simulator.v16 import Talk16
from tests.server import running

CITY = read(SCENARIO)
# A Friday in January, midnight in Hannover.
FRIDAY = datetime(2027, 1, 7, 23, tzinfo=UTC)
HOUR = timedelta(hours=1)


def share_in_use(kind: str, at: datetime) -> float:
    """Of 200 charging points, all looked at from midnight on."""
    busy = 0
    for number in range(200):
        for visit in CITY.visits(KINDS[kind], f"S-{number}", 1, FRIDAY):
            if visit.leaves > at:
                busy += visit.arrives <= at
                break
    return busy / 200


def test_places_are_busy_when_people_are_there() -> None:
    noon, night = FRIDAY + 11 * HOUR, FRIDAY + 26 * HOUR
    saturday = noon + 24 * HOUR
    assert share_in_use("work", noon) > 0.6 > 0.2 > share_in_use("work", saturday)
    assert share_in_use("home", night) > 0.4 > 0.25 > share_in_use("home", noon)
    assert share_in_use("shop", noon) > 0.2
    assert share_in_use("shop", night) == 0
    assert share_in_use("depot", night) > 0.9
    assert share_in_use("depot", noon) == 0


def test_the_same_scenario_is_the_same_city() -> None:
    def cars(begin: datetime) -> list[object]:
        return list(islice(CITY.visits(KINDS["motorway"], "S-1", 1, begin), 20))

    assert cars(FRIDAY) == cars(FRIDAY)
    # Starting again later that day finds the same cars.
    later = FRIDAY + 9 * HOUR
    assert cars(later)[0] == next(v for v in cars(FRIDAY) if v.leaves > later)  # type: ignore[attr-defined]
    assert CITY.sites(3)[:16] == CITY.sites()[:16]
    other = replace(CITY, seed=2)
    assert other.sites()[0].latitude != CITY.sites()[0].latitude


def test_visits_come_one_after_the_other() -> None:
    for kind in KINDS.values():
        visits = list(islice(CITY.visits(kind, "S-1", 1, FRIDAY), 50))
        assert visits[0].leaves > FRIDAY
        for one, following in pairwise(visits):
            assert one.arrives < one.leaves < following.arrives


def test_a_van_is_back_every_evening_with_what_its_route_has_left() -> None:
    depot = next(site for site in CITY.sites() if site.vans)
    assert depot.vans.keys() == {(station, 1) for station in depot.stations}
    assert len({van.card for site in CITY.sites() for van in site.vans.values()}) == 20
    for van in depot.vans.values():
        visits = CITY.van_visits(van, FRIDAY)
        before = next(visits)
        assert before.leaves > FRIDAY
        for _ in range(12):
            before.car.soc = van.percent
            visit = next(visits)
            here = visit.leaves.astimezone(CITY.timezone)
            assert visit.card == van.card
            at = van.leaves_at[here.weekday()]
            assert at
            late = here - datetime.combine(here.date(), at, CITY.timezone)
            assert timedelta() <= late <= timedelta(minutes=10)
            assert timedelta(hours=7) < visit.arrives - before.leaves < timedelta(hours=12.5)
            used = (van.percent - visit.car.soc) / 100 * van.model.battery_wh / 1000
            assert 0.79 * van.kwh < used < 1.21 * van.kwh
            before = visit


def test_timetables_are_told_by_the_real_clock() -> None:
    van = replace(
        next(iter(next(site for site in CITY.sites() if site.vans).vans.values())),
        leaves_at=(*[time(6, 30)] * 5, None, None),
    )
    assert van.name == "Van 5-1-1"
    assert van.timetable(CITY.timezone, timedelta()) == ["06:30"] * 5 + [None, None]
    # In the city it is 14 hours later, so its Monday morning is a Sunday afternoon.
    shifted = van.timetable(CITY.timezone, 14 * HOUR)
    assert shifted == ["16:30"] * 4 + [None, None, "16:30"]


def test_a_van_that_didnt_charge_lacks_it_the_next_day_too() -> None:
    van = next(iter(next(site for site in CITY.sites() if site.vans).vans.values()))
    one, other = CITY.van_visits(van, FRIDAY), CITY.van_visits(van, FRIDAY)
    first = next(one)
    assert first == next(other)
    first.car.soc = van.percent
    assert next(one).car.soc > next(other).car.soc >= 5
    # And as if it were another day.
    shifted = next(CITY.van_visits(van, FRIDAY - 48 * HOUR, 48 * HOUR))
    assert shifted.leaves + 48 * HOUR == next(CITY.van_visits(van, FRIDAY)).leaves


def test_neighbours_lose_their_signal_at_the_same_time() -> None:
    one = CITY.sites()[0]
    city = replace(CITY, trouble=replace(CITY.trouble, lost_signals_per_day=200))
    here = list(islice(city.silences(one, FRIDAY), 30))
    assert all(span.ends > FRIDAY for span in here)
    next_door = replace(one, latitude=one.latitude + 0.001)  # about 110 m
    there = list(islice(city.silences(next_door, FRIDAY), 30))
    assert len(set(here) & set(there)) > 20
    # No site of the smaller city is near this one.
    assert list(city.silences(replace(one, latitude=one.latitude + 1), FRIDAY)) == []
    never = replace(city, trouble=replace(CITY.trouble, lost_signals_per_day=0))
    assert list(never.silences(one, FRIDAY)) == []


def test_as_many_faults_as_the_scenario_says() -> None:
    until = FRIDAY + 100 * 24 * HOUR
    count = 0
    for number in range(20):
        for fault in CITY.faults(f"S-{number}", 1, FRIDAY):
            if fault.begins > until:
                break
            count += 1
            assert timedelta() < fault.ends - fault.begins <= 8 * HOUR
    # 0.05 a day at 20 charging points for 100 days.
    assert 80 < count < 120


def test_a_shift_makes_it_another_time_of_the_day() -> None:
    as_if = CITY.visits(KINDS["depot"], "S-1", 1, FRIDAY - 48 * HOUR, shift=48 * HOUR)
    real = CITY.visits(KINDS["depot"], "S-1", 1, FRIDAY)
    for one, other in islice(zip(as_if, real, strict=False), 5):
        assert one.arrives + 48 * HOUR == other.arrives
        assert one.car == other.car


def test_guests_change_nothing_but_how_drivers_pay() -> None:
    shop = KINDS["shop"]
    without = list(islice(CITY.visits(shop, "S-1", 1, FRIDAY), 400))
    some = list(islice(CITY.visits(shop, "S-1", 1, FRIDAY, guests=0.4), 400))
    assert not any(one.is_guest for one in without)
    assert [replace(one, is_guest=False) for one in some] == without
    assert 0.33 < sum(one.is_guest for one in some) / 400 < 0.47


def test_the_scenario() -> None:
    sites = CITY.sites()
    identities = [identity for site in sites for identity in site.stations]
    assert len(identities) == len(set(identities)) == 100
    assert len({site.name for site in sites}) == len(sites) == 33
    # Not farther away than it says: 6 km are 0.054 degrees of latitude.
    assert all(abs(site.latitude - 52.375) < 0.055 for site in sites[:16])


@pytest.mark.parametrize(
    ("old", "new", "words"),
    [
        ('kind = "shop"', 'kind = "pub"', "kind of Market has to be one of home"),
        ("within_km = 9\n", "", "within_km"),
        ("seed = 1\n", "", "seed"),
        ("seed = 1\n", "seed = 1\nsize = 3\n", "size"),
        ('timezone = "Europe/Berlin"\n', "", "timezone is missing"),
        ("Europe/Berlin", "Europe/Hannover", "Europe/Hannover"),
        ("seed = 1\n", "seed 1\n", "line"),
        ('"Market"', '"Van depot"', "same name"),
        ("drivers = 400", "drivers = 0", "drivers"),
        ("stay_kwh = 60\n", "", "Van depot needs both"),
        ("battery_kw = 50\n", "", "Van depot needs both battery"),
        ("grid = 0.35\n", "", "Van depot needs grid"),
        ("stay_kwh = 60\n", "stay_kwh = 60\nsolar_kw = 9\n", "Van depot needs grid and building"),
        ('kind = "depot"', 'kind = "work"', "Van depot has to be a depot"),
        ('name = "Fast charging"', 'name = "Everyone"', "a name of its own"),
        ('name = "Fast charging"', 'name = "Fast"', "Market has a price_list"),
        ("guests = 0.4", "guests = 40", "guests of Market"),
    ],
)
def test_a_wrong_scenario_says_what_is_wrong(
    tmp_path: Path, old: str, new: str, words: str
) -> None:
    text = SCENARIO.read_text()
    assert old in text
    path = tmp_path / "wrong.toml"
    path.write_text(text.replace(old, new))
    with pytest.raises(ValueError, match=words):
        read(path)


def test_a_file_that_isnt_there(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="can't be read"):
        read(tmp_path / "none.toml")


@pytest.mark.parametrize("known_for", [None, timedelta(hours=1)])
def test_cars_that_were_there_before_are_reported_late(known_for: timedelta | None) -> None:
    depot = CITY.sites()[-1]
    site = replace(depot, stations=depot.stations[:1])
    now = datetime.now(UTC)
    # As if it were one in the morning, when the vans have been there for hours.
    shift = FRIDAY + HOUR - now
    visit = next(CITY.van_visits(site.vans[site.stations[0], 1], now, shift))

    async def everything() -> None:
        async with running(Talk16.subprotocol) as server:
            until = asyncio.Event()
            free_since = now - known_for if known_for else None
            added = {site.stations[0]: Added("7", "secret", free_since)}
            town = asyncio.create_task(
                live(server.address, CITY, [site], added, [Talk16], until=until, shift=shift)
            )
            start = await server.heard("StartTransaction")
            began = datetime.fromisoformat(start["timestamp"])
            arrived = max(visit.arrives, free_since or visit.arrives)
            assert abs((began - arrived).total_seconds()) < 2
            assert start["idTag"] == visit.card
            measured = await server.heard("MeterValues")
            first = datetime.fromisoformat(measured["meterValue"][0]["timestamp"])
            assert (first - began).total_seconds() == pytest.approx(900, abs=2)
            until.set()
            stop = await server.heard("StopTransaction")
            assert stop["reason"] == "EVDisconnected"
            assert stop["meterStop"] > 5_000
            await town

    asyncio.run(everything())


def test_it_says_when_the_last_reports_took_too_long(caplog: pytest.LogCaptureFixture) -> None:
    depot = CITY.sites()[-1]
    site = replace(depot, stations=depot.stations[:1])
    shift = FRIDAY + HOUR - datetime.now(UTC)

    async def everything() -> None:
        async with running(Talk16.subprotocol) as server:
            until = asyncio.Event()
            town = asyncio.create_task(
                live(
                    server.address,
                    CITY,
                    [site],
                    {site.stations[0]: Added("7", "secret", None)},
                    [Talk16],
                    until=until,
                    shift=shift,
                    patience=0,
                )
            )
            await server.heard("StartTransaction")
            until.set()
            await town

    asyncio.run(everything())
    assert "did not take every last report" in caplog.text


def test_what_was_added_is_taken_away_again(monkeypatch: pytest.MonkeyPatch) -> None:
    there: dict[str, list[dict[str, Any]]] = {
        "/stations": [{"id": "1", "identity": "han-1-1-1", "site_id": "2"}],
        "/sites": [{"id": "2", "name": "Lindenhof 1"}, {"id": "3", "name": "Somebody's"}],
        # As the server writes them.
        "/cards?limit=100": [{"id": "4", "number": "HAN-CARD-1"}, {"id": "5", "number": "04A1"}],
        "/vehicles": [{"id": "6", "name": "Van 5-1-1"}, {"id": "7", "name": "Van 1"}],
        "/price-lists": [
            {"id": "8", "name": "Everyone", "usual": True, "sites": [], "stations": []},
            {"id": "9", "name": "Fast charging", "usual": False, "sites": [], "stations": []},
        ],
    }
    gone = set()

    def call(_: Api, method: str, path: str, body: Any = None) -> Any:
        path = path.removeprefix("/organisations/7")
        if method == "POST":
            return {"token": "secret"}
        if method == "GET":
            return [one for one in there[path] if one["id"] not in gone]
        gone.add(path.rpartition("/")[2])
        return None

    monkeypatch.setattr(Api, "_call", call)
    city = replace(CITY, prefix="han")
    Api("http://test", "mira@example.com", "secret", "7").clear(city, city.sites())
    assert gone == {"1", "2", "4", "6", "8", "9"}
