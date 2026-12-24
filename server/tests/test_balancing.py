"""Load management with a real database. What it asks for in general is in test_planning.py."""

import asyncio
import contextlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from pydantic import PostgresDsn
from sqlalchemy import Engine, text

from chargeweave import balancing, changes
from chargeweave.balance import balance
from chargeweave.balancing import Balancer, needs
from chargeweave.config import Settings

from .conftest import Api


@dataclass
class Site:
    """A site whose stations do what they are told, or not, straight in the database."""

    api: Api
    owner: Engine
    token: str
    base: str
    id: str
    circuit: str
    stations: dict[str, str] = field(default_factory=dict)

    def sql(self, statement: str, **values: Any) -> list[Any]:
        with self.owner.begin() as db:
            found = db.execute(text(statement), values)
            return list(found) if found.returns_rows else []

    def station(self, name: str, amps: int = 32) -> None:
        path = f"{self.base}/sites/{self.id}/stations"
        self.stations[name] = self.api.post(path, 201, self.token, name=name, identity=name)["id"]
        self.wire(name, {"circuit_id": self.circuit, "amps": amps, "phases": "L1L2L3"})
        self.sql(
            "UPDATE stations SET last_seen_at = now(), connection_id = uuidv7() WHERE name = :name",
            name=name,
        )

    def wire(self, name: str, wiring: dict[str, Any] | None) -> None:
        path = f"{self.base}/stations/{self.stations[name]}/wiring"
        assert self.api.call("PUT", path, {"wiring": wiring}, self.token)[0] == 200

    def car(self, name: str) -> None:
        self.sql(
            "INSERT INTO charging_sessions"
            " (organisation_id, station_id, transaction_id, evse, started_at)"
            " SELECT organisation_id, id, 'x', 1, now() FROM stations WHERE name = :name",
            name=name,
        )

    def takes(self, name: str, amps: int) -> None:
        self.sql(
            "UPDATE charging_sessions SET amps = ARRAY[:amps, 0, 0],"
            " measured_at = now() + interval '3 minutes'"
            " WHERE station_id = (SELECT id FROM stations WHERE name = :name)",
            name=name,
            amps=amps,
        )

    def balance(self) -> None:
        async def work(sessions: Any) -> None:
            await Balancer(sessions).balance(UUID(self.base.split("/")[-1]), UUID(self.id))

        self.api.in_server(work)

    def asked(self) -> dict[str, int | None]:
        rows = self.sql(
            "SELECT name || ' ' || kind AS what, asked_amps FROM charging_limits"
            " JOIN stations ON stations.id = station_id WHERE asked_at IS NOT NULL ORDER BY what"
        )
        return {row.what: row.asked_amps for row in rows}

    def answer(self, *names: str) -> None:
        """What the gateway does when the station agrees."""
        self.sql(
            "UPDATE charging_limits SET amps = asked_amps, until = asked_until, asked_at = NULL,"
            " asked_amps = NULL, asked_until = NULL, doubt_amps = NULL, doubt_until = NULL,"
            " answered_at = now(), turned_at = now()"
            " FROM stations WHERE stations.id = station_id AND name = ANY(:names)"
            " AND asked_at IS NOT NULL",
            names=list(names or self.stations),
        )

    def settle(self) -> dict[str, int]:
        """What everyone may take in the end."""
        for _ in range(6):
            self.balance()
            if not self.asked():
                rows = self.sql(
                    "SELECT name, charging_limits.amps FROM charging_limits"
                    " JOIN stations ON stations.id = station_id WHERE kind = 'now' ORDER BY name"
                )
                return {row.name: row.amps for row in rows}
            self.answer()
        raise AssertionError("it never comes to rest")


@pytest.fixture
def site(api: Api, owner: Engine) -> Iterator[Site]:
    token = api.account("mira@example.com")
    base = f"/organisations/{api.organisation(token)}"
    made = api.post(f"{base}/sites", 201, token, name="Harbour", address="Kiel")["id"]
    circuit = api.post(f"{base}/sites/{made}/circuits", 201, token, name="Main", amps=40)["id"]
    yield Site(api, owner, token, base, made, circuit)


def test_less_comes_before_more(site: Site) -> None:
    for name in "ab":
        site.station(name)
    site.car("a")
    site.balance()
    assert site.asked() == {"a fallback": 20, "b fallback": 20}
    site.answer()
    site.balance()
    assert site.asked() == {"b now": 0}
    site.balance()
    assert site.asked() == {"b now": 0}, "it isn't asked twice"
    site.answer()
    assert site.settle() == {"a": 32, "b": 0}

    site.car("b")
    site.balance()
    assert site.asked() == {"a now": 20}
    # It hasn't answered, so the other has to wait.
    site.balance()
    assert site.asked() == {"a now": 20}
    site.answer()
    site.balance()
    assert site.asked() == {"b now": 20}
    assert site.settle() == {"a": 20, "b": 20}


def test_a_silent_station_is_not_counted_on_and_asked_again_later(site: Site) -> None:
    for name in "ab":
        site.station(name)
        site.car(name)
    assert site.settle() == {}, "the fallback is the right limit already"
    site.sql("UPDATE circuits SET amps = 30")
    site.balance()
    assert site.asked() == {"a fallback": 15, "b fallback": 15, "a now": 15, "b now": 15}
    site.answer("b")
    since = "UPDATE charging_limits SET asked_at = now() - make_interval(secs => :secs)"
    site.sql(since + " WHERE asked_at IS NOT NULL", secs=60)
    site.balance()
    assert site.asked() == {
        "a fallback": 15,
        "a now": 15,
        "b fallback": 10,
        "b now": 10,
    }, "a may still take 20"
    site.sql(since + " WHERE asked_at IS NOT NULL", secs=150)
    assert site.settle() == {"a": 15, "b": 15}


def test_a_station_that_refuses_counts_with_all_it_can_take(site: Site) -> None:
    for name in "ab":
        site.station(name)
        site.car(name)
    site.balance()
    site.answer("b")
    site.sql(
        "UPDATE charging_limits SET refusal = 'NotSupported', answered_at = now(),"
        " asked_at = NULL, asked_amps = NULL WHERE amps IS NULL"
    )
    assert site.settle() == {"b": 8}
    # After a while it is asked again.
    site.sql("UPDATE charging_limits SET answered_at = now() - interval '11 minutes'")
    site.balance()
    assert site.asked() == {"a fallback": 20}, "the other can only have more once it agrees"
    assert site.settle() == {"b": 20}


def test_a_station_that_ignores_its_limit_counts_in_full(site: Site) -> None:
    for name in "ab":
        site.station(name, amps=24)
        site.car(name)
    site.sql("UPDATE circuits SET amps = 30")
    assert site.settle() == {}
    site.sql("UPDATE circuits SET amps = 32")
    assert site.settle() == {"a": 16, "b": 16} or site.settle() == {}
    site.takes("a", 24)
    site.sql(
        "INSERT INTO charging_limits (organisation_id, station_id, evse, kind, amps, until,"
        " answered_at) SELECT organisation_id, id, 1, 'now', 10, now() + interval '9 minutes',"
        " now() FROM stations WHERE name = 'a' ON CONFLICT (station_id, evse, kind)"
        " DO UPDATE SET amps = 10, until = excluded.until, answered_at = now()"
    )
    site.balance()
    assert site.asked()["b now"] == 8


def test_a_station_may_go_by_what_it_was_just_asked_for(site: Site) -> None:
    """It takes more as soon as it hears it. Its answer comes later, on a busy gateway much."""
    for name in "ab":
        site.station(name)
    site.car("a")
    site.sql("UPDATE circuits SET amps = 20")
    assert site.settle() == {"a": 20, "b": 0}
    site.sql("UPDATE circuits SET amps = 30")
    site.balance()
    site.answer("b")
    assert site.asked() == {"a fallback": 15, "a now": 30}
    site.takes("a", 30)
    site.balance()
    assert site.asked() == {"a fallback": 15, "a now": 30}, "nothing is wrong with it"
    # What it was asked for has run out by then.
    until = (
        "UPDATE charging_limits SET asked_until = now() - interval '1 minute' WHERE kind = 'now'"
    )
    site.sql(until + " AND asked_at IS NOT NULL")
    site.balance()
    assert "b fallback" in site.asked()


def test_a_station_may_not_take_more_than_it_was_ever_asked_for(site: Site) -> None:
    for name in "ab":
        site.station(name)
    site.car("a")
    site.sql("UPDATE circuits SET amps = 20")
    assert site.settle() == {"a": 20, "b": 0}
    site.sql("UPDATE circuits SET amps = 30")
    site.balance()
    site.answer("b")
    site.takes("a", 34)
    site.balance()
    assert "b fallback" in site.asked()


def test_a_station_can_ignore_its_fallback_too(site: Site) -> None:
    for name in "ab":
        site.station(name)
        site.car(name)
    assert site.settle() == {}, "20 A each is the fallback already"
    site.takes("a", 32)
    site.balance()
    assert site.asked() == {"b fallback": 8, "b now": 8}


def test_what_the_circuits_carry(site: Site) -> None:
    row = site.api.post(
        f"{site.base}/sites/{site.id}/circuits",
        201,
        site.token,
        name="Row",
        amps=35,
        parent_id=site.circuit,
    )["id"]
    for name in "abc":
        site.station(name)
    site.wire("b", {"circuit_id": row, "amps": 32, "phases": "L2L3L1"})
    site.wire("c", {"circuit_id": row, "amps": 32, "phases": "L3"})
    path = f"{site.base}/circuits/{site.circuit}"
    site.api.call("PUT", f"{path}/building", {"amps": 4}, site.token)

    def shown() -> tuple[dict[str, Any], dict[str, Any]]:
        status, power = site.api.call("GET", f"{site.base}/sites/{site.id}/power", None, site.token)
        assert status == 200
        names = {id: name for name, id in site.stations.items()}
        circuits = {
            "Row" if one["circuit_id"] == row else "Main": (one["used"], one["given"])
            for one in power["circuits"]
        }
        points = {
            names[one["station_id"]]: (one["state"], one["limit"], one["amps"])
            for one in power["points"]
        }
        cars = {
            row.name
            for row in site.sql(
                "SELECT name FROM charging_sessions JOIN stations ON stations.id = station_id"
            )
        }
        assert {names[one["station_id"]] for one in power["points"] if one["in_use"]} == cars
        return circuits, points

    # Nobody has agreed to anything, so all count in full.
    circuits, points = shown()
    assert circuits == {"Main": ([0, 0, 0], [68, 68, 100]), "Row": ([0, 0, 0], [32, 32, 64])}
    assert points == dict.fromkeys("abc", ("asked", None, None))

    for name in "ab":
        site.car(name)
    site.settle()
    site.sql("UPDATE charging_sessions SET amps = ARRAY[10, 9.5, 8], measured_at = now()")
    key = site.api.post(f"{path}/meter-key", 200, site.token)["key"]
    site.api.post(f"{path}/measurements", 204, key, amps=[1, 2, 3])
    limits = {name: one[1] for name, one in shown()[1].items()}
    a, b, c = limits["a"], limits["b"], limits["c"]
    circuits, points = shown()
    assert circuits == {
        "Main": ([19, 21.5, 20.5], [a + b + 2, a + b + 3, a + b + c + 4]),
        "Row": ([8, 10, 9.5], [b, b, b + c]),
    }
    assert points == {
        "a": ("follows", a, [10, 9.5, 8]),
        "b": ("follows", b, [8, 10, 9.5]),
        "c": ("follows", c, None),
    }

    site.sql("UPDATE stations SET connection_id = NULL WHERE name = 'c'")
    site.sql(
        "UPDATE charging_limits SET refusal = 'Rejected', answered_at = now()"
        " WHERE station_id = CAST(:id AS uuid)",
        id=site.stations["b"],
    )
    site.sql(
        "INSERT INTO charging_limits (organisation_id, station_id, evse, kind, amps, until)"
        " SELECT organisation_id, id, 1, 'now', 0, now() + interval '9 minutes'"
        " FROM stations WHERE name = 'a'"
        " ON CONFLICT (station_id, evse, kind) DO UPDATE SET amps = 0, until = excluded.until"
    )
    circuits, points = shown()
    assert {name: one[0] for name, one in points.items()} == {
        "a": "waits",
        "b": "refuses",
        "c": "offline",
    }
    assert circuits["Row"][1] == [32, 32, 32 + c], "one that refuses counts in full"
    site.takes("a", 9)
    site.sql("UPDATE charging_limits SET answered_at = now() WHERE kind = 'now'")
    assert shown()[1]["a"][0] == "ignores"


def test_what_a_car_does_not_take_goes_to_the_others(site: Site) -> None:
    for name in "ab":
        site.station(name)
        site.car(name)
    site.sql("UPDATE circuits SET amps = 38")
    site.settle()
    site.sql("UPDATE circuits SET amps = 40")
    site.settle()
    site.sql(
        "INSERT INTO charging_limits (organisation_id, station_id, evse, kind, amps, until,"
        " answered_at, turned_at) SELECT organisation_id, id, 1, 'now', 20,"
        " now() + interval '9 minutes', now(), now() FROM stations"
        " ON CONFLICT (station_id, evse, kind) DO UPDATE SET amps = 20, until = excluded.until"
    )
    site.takes("a", 10)
    assert site.settle() == {"a": 12, "b": 28}


def test_a_station_that_only_says_its_power(site: Site) -> None:
    for name in "ab":
        site.station(name, amps=300)
        site.car(name)
    # The fallback isn't raised for one amp, so in the end each has a limit for now.
    site.sql("UPDATE circuits SET amps = 398")
    site.settle()
    site.sql("UPDATE circuits SET amps = 400")
    assert site.settle() == {"a": 200, "b": 200}
    site.sql(
        "UPDATE charging_sessions SET power_w = 23000, measured_at = now() + interval '3 minutes'"
        " WHERE station_id = (SELECT id FROM stations WHERE name = 'a')"
    )
    # 23 kW are at most 100 A, if all of it came from one phase.
    assert site.settle() == {"a": 102, "b": 298}


def test_cars_get_what_the_building_leaves(site: Site) -> None:
    site.station("a")
    site.car("a")
    circuit = f"{site.base}/circuits/{site.circuit}"
    assert site.api.call("PUT", f"{circuit}/building", {"amps": 30}, site.token)[0] == 200
    key = site.api.post(f"{circuit}/meter-key", 200, site.token)["key"]

    def measure(*amps: float) -> None:
        site.api.post(f"{circuit}/measurements", 204, key, amps=amps)

    def limits() -> dict[str, int]:
        site.settle()
        rows = site.sql(
            "SELECT DISTINCT ON (kind) kind, amps FROM charging_limits ORDER BY kind, until DESC"
        )
        return {row.kind: row.amps for row in rows}

    # Nobody measures, so it counts with all it can take.
    assert limits() == {"fallback": 10}
    # The phase with the least left decides, and 1 A stays free.
    measure(4, 17.2, -3)
    assert limits() == {"fallback": 10, "now": 21}
    measure(25, 0, 0)
    assert limits() == {"fallback": 10, "now": 14}
    # It counts with the highest of the last two minutes.
    measure(0, 0, 0)
    assert limits() == {"fallback": 10, "now": 14}
    site.sql("UPDATE building_readings SET at = at - interval '2 minutes' WHERE amps[1] = 25")
    site.sql("UPDATE building_readings SET at = at - interval '2 minutes' WHERE amps[1] = 4")
    assert limits() == {"fallback": 10, "now": 32}
    # Who measures more than was entered is right.
    measure(33, 0, 0)
    assert limits() == {"fallback": 6, "now": 6}
    # The meter stops reporting.
    site.sql("UPDATE building_readings SET at = at - interval '2 minutes'")
    assert limits() == {"fallback": 10, "now": 10}


def test_a_building_that_takes_more_is_heard_at_once(site: Site, database_url: str) -> None:
    circuit = f"{site.base}/circuits/{site.circuit}"
    site.api.call("PUT", f"{circuit}/building", {"amps": 30}, site.token)
    key = site.api.post(f"{circuit}/meter-key", 200, site.token)["key"]
    with psycopg.connect(database_url, autocommit=True) as listener:
        listener.execute(f"LISTEN {changes.SITES}")
        for amps, is_news in ((5, True), (5, False), (3, False), (9, True)):
            site.api.post(f"{circuit}/measurements", 204, key, amps=[0, amps, 0])
            heard = [one.payload for one in listener.notifies(timeout=0.3)]
            assert heard == [f"{site.base.split('/')[-1]} {site.id}"] * is_news, amps


def test_a_station_without_a_circuit_forgets_its_limits(site: Site) -> None:
    site.station("a")
    site.balance()
    site.answer()
    site.wire("a", None)
    site.balance()
    assert site.asked() == {"a fallback": None}


def test_one_that_was_never_there_counts_too(site: Site) -> None:
    for name in "ab":
        site.station(name)
    site.sql("UPDATE stations SET connection_id = NULL, last_seen_at = NULL WHERE name = 'a'")
    site.car("b")
    assert site.settle() in ({}, {"b": 8})
    assert site.sql("SELECT amps FROM charging_limits WHERE kind = 'fallback'")[0].amps == 8


@pytest.mark.parametrize(
    ("taken", "may", "need"),
    [(None, 16, None), (16, 16, None), (15.2, 16, None), (14, 16, 16), (9.3, 16, 12), (0.4, 16, 6)],
)
def test_what_a_car_needs(taken: float | None, may: int, need: int | None) -> None:
    assert needs(taken, may) == need


def test_it_starts_by_itself_and_hears_of_changes(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(balancing, "EVERY", 1000.0)

    async def asked(want: dict[str, int | None]) -> None:
        async with asyncio.timeout(5):
            while await asyncio.to_thread(site.asked) != want:  # noqa: ASYNC110
                await asyncio.sleep(0.02)

    async def work(sessions: Any) -> None:
        balancer = Balancer(sessions)
        running = asyncio.create_task(balancer.run())
        try:
            await asked({"a fallback": 32})
            site.answer()
            site.sql("UPDATE circuits SET amps = 10")
            balancer.hear_of_stations(f"{site.base.split('/')[-1]}:{site.stations['a']}")
            await asked({"a fallback": 10, "a now": 0})
            site.answer()
            site.sql("UPDATE circuits SET amps = 8")
            balancer.hear_of_site(f"{site.base.split('/')[-1]} {site.id}")
            await asked({"a fallback": 8})
        finally:
            running.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await running

    site.station("a")
    site.api.in_server(work)


def test_it_looks_again_soon_after_another_server(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(balancing, "EVERY", 1000.0)
    site.station("a")

    async def work(sessions: Any) -> None:
        async with sessions.begin() as other:
            key = text("SELECT pg_advisory_xact_lock(hashtextextended(:name, 0))")
            await other.execute(key, {"name": f"power {site.id}"})
            running = asyncio.create_task(Balancer(sessions).run())
            await asyncio.sleep(0.3)
            assert await asyncio.to_thread(site.asked) == {}
        try:
            async with asyncio.timeout(5):
                while not await asyncio.to_thread(site.asked):  # noqa: ASYNC110
                    await asyncio.sleep(0.02)
        finally:
            running.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await running

    site.api.in_server(work)


def test_a_busy_building_does_not_wake_the_other_sites(
    site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With thousands of sites that kept a server from doing anything else."""
    monkeypatch.setattr(balancing, "EVERY", 1000.0)
    site.station("a")
    looked: list[UUID] = []

    async def note(_: Balancer, __: UUID, site_id: UUID) -> bool:
        looked.append(site_id)
        return False

    monkeypatch.setattr(Balancer, "balance", note)
    organisation, other = site.base.split("/")[-1], uuid4()

    async def work(sessions: Any) -> None:
        balancer = Balancer(sessions)
        running = asyncio.create_task(balancer.run())
        await asyncio.sleep(0.3)
        balancer.hear_of_site(f"{organisation} {other}")
        await asyncio.sleep(0.3)
        balancer.hear_of_site(f"{organisation} {other} rewired")
        await asyncio.sleep(0.3)
        running.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await running

    site.api.in_server(work)
    assert looked == [UUID(site.id), other, other]


def test_what_is_urgent_is_looked_at_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """When there is too much to do, a building that takes more doesn't wait behind the rest."""
    monkeypatch.setattr(balancing, "AT_ONCE", 1)
    organisation, station = uuid4(), uuid4()
    usual, changed, building = uuid4(), uuid4(), uuid4()
    looked: list[UUID] = []

    async def find(balancer: Balancer) -> None:
        balancer._sites = {station: (organisation, changed)}
        balancer._next = {(organisation, usual): 0.0}
        balancer.hear_of_stations(f"{organisation}:{station}")
        balancer.hear_of_site(f"{organisation} {building}")

    async def note(balancer: Balancer, _: UUID, site_id: UUID) -> bool:
        looked.append(site_id)
        if looked == [building]:
            # In the middle of looking at it, so once more afterwards.
            balancer.hear_of_site(f"{organisation} {building}")
        await asyncio.sleep(0)
        return False

    monkeypatch.setattr(Balancer, "_find_stations", find)
    monkeypatch.setattr(Balancer, "balance", note)

    async def work() -> None:
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(0.3):
                await Balancer(None).run()  # type: ignore[arg-type]

    asyncio.run(work())
    assert looked == [building, building, changed, usual]


def test_a_site_is_quiet_when_nothing_can_change(site: Site) -> None:
    def quiet() -> bool:
        found: list[bool] = []

        async def work(sessions: Any) -> None:
            organisation = UUID(site.base.split("/")[-1])
            found.append(await Balancer(sessions).balance(organisation, UUID(site.id)))

        site.api.in_server(work)
        return found[0]

    site.station("a")
    assert not quiet(), "it is asked for its fallback"
    assert not quiet(), "it hasn't answered"
    site.answer()
    assert not quiet(), "it is asked to take nothing without a car"
    site.answer()
    assert quiet()
    site.car("a")
    site.settle()
    assert not quiet(), "with a car, its needs and its turn change"
    site.sql("DELETE FROM charging_sessions")
    site.settle()
    assert quiet()
    site.sql("UPDATE stations SET connection_id = NULL")
    assert not quiet(), "it may come back"


def test_the_process_shares_power_until_it_is_stopped(site: Site, database_url: str) -> None:
    site.station("a")

    async def work(_: Any) -> None:
        stop = asyncio.Event()
        running = asyncio.create_task(
            balance(Settings(database_url=PostgresDsn(database_url)), stop)
        )
        async with asyncio.timeout(5):
            while not await asyncio.to_thread(site.asked):  # noqa: ASYNC110
                await asyncio.sleep(0.02)
            site.answer()
            path = f"{site.base}/circuits/{site.circuit}"
            change = {"name": "Main", "amps": 12}
            await asyncio.to_thread(site.api.call, "PATCH", path, change, site.token)
            while await asyncio.to_thread(site.asked) != {"a fallback": 12, "a now": 0}:  # noqa: ASYNC110
                await asyncio.sleep(0.02)
            stop.set()
            await running

    site.api.in_server(work)
