"""Cars that wait for cheap electricity. When to charge in general is in test_optimising.py."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from pydantic import PostgresDsn
from sqlalchemy import Engine

from chargeweave.config import Settings
from chargeweave.planner import plan
from chargeweave.prices import QUARTER, expected, midnight, quarter
from chargeweave.waiting import Planner, known_prices

from .conftest import Api
from .test_balancing import Site, site

__all__ = ["site"]

HOUR = timedelta(hours=1)
CHEAP, USUAL = 20, 200


class Waiting:
    """A site where cars stay for eight hours, and it is cheap from two to four hours from now."""

    def __init__(self, site: Site) -> None:
        self.site = site
        self.now = datetime.now(UTC)
        self.cheap = quarter(self.now) + 2 * HOUR
        start = quarter(self.now) - 24 * HOUR
        for number in range(3 * 96):
            at = start + number * QUARTER
            euros = CHEAP if self.cheap <= at < self.cheap + 2 * HOUR else USUAL
            site.sql("INSERT INTO exchange_prices VALUES (:at, :euros)", at=at, euros=euros)
        self.stay(8, 15)

    def stay(self, hours: int, kwh: int) -> None:
        body = {"stay": {"hours": hours, "kwh": kwh}}
        path = f"{self.site.base}/sites/{self.site.id}/stay"
        assert self.site.api.call("PUT", path, body, self.site.token)[0] == 200

    def car(self, name: str, *, minutes: float = 5, amps: tuple[int, ...] = (16, 16, 16)) -> None:
        """One that has been charging for so long."""
        self.site.car(name)
        self.reads(name, amps)
        self.alter(name, f"started_at = now() - interval '{minutes} minutes'")

    def reads(self, name: str, amps: tuple[int, ...], kwh: float = 0.5) -> None:
        values = ", ".join(map(str, amps))
        self.alter(
            name,
            f"amps = ARRAY[{values}], measured_at = now(), meter_start_wh = 1000,"
            f" meter_wh = 1000 + {kwh * 1000}",
        )

    def alter(self, name: str, change: str) -> None:
        self.site.sql(
            f"UPDATE charging_sessions SET {change}"
            " WHERE station_id = (SELECT id FROM stations WHERE name = :name)",
            name=name,
        )

    def plan(self) -> None:
        async def work(sessions: Any) -> None:
            async with sessions.begin() as db:
                prices = await known_prices(db, datetime.now(UTC))
            organisation = UUID(self.site.base.split("/")[-1])
            await Planner(sessions).plan(organisation, UUID(self.site.id), prices)

        self.site.api.in_server(work)

    def planned(self) -> dict[str, int | None]:
        """The most each car should get now, of those with a plan that counts."""
        rows = self.site.sql(
            "SELECT stations.name, charging_plans.amps FROM charging_plans"
            " JOIN charging_sessions ON charging_sessions.id = session_id"
            " JOIN stations ON stations.id = station_id WHERE until > now() ORDER BY name"
        )
        return {row.name: row.amps for row in rows}

    def session(self) -> Any:
        path = f"{self.site.base}/charging-sessions"
        return self.site.api.call("GET", path, token=self.site.token)[1][0]

    def states(self) -> set[str]:
        path = f"{self.site.base}/sites/{self.site.id}/power"
        points = self.site.api.call("GET", path, token=self.site.token)[1]["points"]
        return {point["state"] for point in points}


@pytest.fixture
def waiting(site: Site) -> Waiting:
    return Waiting(site)


def test_a_car_waits_for_the_cheap_hours_and_then_charges(waiting: Waiting) -> None:
    waiting.site.station("a")
    waiting.car("a")
    waiting.plan()
    assert waiting.planned() == {"a": 0}
    assert waiting.session()["waits_until"] == waiting.cheap.isoformat().replace("+00:00", "Z")
    assert waiting.site.settle() == {"a": 0}
    assert waiting.states() == {"saves"}

    waiting.site.sql("UPDATE exchange_prices SET euros_per_mwh = 10 WHERE starts_at <= now()")
    waiting.plan()
    assert waiting.planned() == {"a": None}, "maybe it can take more than it has shown"
    assert waiting.session()["waits_until"] is None
    assert waiting.site.settle() == {"a": 32}
    assert waiting.states() == {"follows"}


def test_without_a_new_plan_cars_charge(waiting: Waiting) -> None:
    waiting.site.station("a")
    waiting.car("a")
    waiting.plan()
    assert waiting.site.settle() == {"a": 0}
    waiting.site.sql("UPDATE charging_plans SET until = now()")
    assert waiting.site.settle() == {"a": 32}
    assert waiting.session()["waits_until"] is None


def test_without_prices_nobody_waits(waiting: Waiting) -> None:
    waiting.site.station("a")
    waiting.car("a")
    waiting.plan()
    assert waiting.planned() == {"a": 0}
    waiting.site.sql("DELETE FROM exchange_prices")
    waiting.plan()
    assert waiting.planned() == {}


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ("started_at = now() - interval '2 minutes'", "it has to show first what it takes"),
        ("amps = ARRAY[2, 0, 0]", "it hasn't really charged yet"),
        ("meter_wh = 1000 + 15000", "it has got what it needs"),
        ("meter_wh = NULL", "nobody knows what it still needs"),
    ],
)
def test_who_does_not_wait(waiting: Waiting, change: str, why: str) -> None:
    waiting.site.station("a")
    waiting.car("a")
    waiting.alter("a", change)
    waiting.plan()
    assert waiting.planned() == {}, why


def test_a_car_that_stopped_by_itself_is_not_planned(waiting: Waiting) -> None:
    waiting.site.station("a")
    waiting.car("a")
    waiting.plan()
    waiting.site.sql(
        "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
        " SELECT organisation_id, id, 1, 1, 'suspended_by_car' FROM stations"
    )
    waiting.plan()
    assert waiting.planned() == {}


def test_a_car_charges_when_it_is_time(waiting: Waiting) -> None:
    waiting.site.station("a")
    waiting.car("a")
    # It leaves before it gets cheap, and just has the time.
    leaves_at = (datetime.now(UTC) + 2 * HOUR).isoformat()
    path = f"{waiting.site.base}/charging-sessions/{waiting.session()['id']}/wish"
    body = {"wish": {"leaves_at": leaves_at, "kwh": 15}}
    assert waiting.site.api.call("PUT", path, body, waiting.site.token)[0] == 200
    waiting.plan()
    assert waiting.planned() == {"a": None}
    # Long after it wanted to leave, it still goes on.
    waiting.alter("a", "leaves_at = now() - interval '3 hours'")
    waiting.plan()
    assert waiting.planned() == {"a": None}


def test_a_plan_remembers_what_a_car_takes(waiting: Waiting) -> None:
    waiting.site.station("a")
    waiting.car("a", amps=(0, 10, 0))
    waiting.plan()
    seen = "SELECT car_amps, car_phases FROM charging_plans"
    assert [tuple(row) for row in waiting.site.sql(seen)] == [(10, "L2")]
    waiting.reads("a", (0, 0, 0))
    waiting.plan()
    assert [tuple(row) for row in waiting.site.sql(seen)] == [(10, "L2")]
    waiting.reads("a", (0, 16, 0))
    waiting.plan()
    assert [tuple(row) for row in waiting.site.sql(seen)] == [(16, "L2")]


def test_cars_that_need_more_than_the_cheap_hours_begin_early(waiting: Waiting) -> None:
    for name in "abc":
        waiting.site.station(name)
        waiting.car(name)
    # 48 A for two hours, on a circuit for 40 A: together they need two and a half.
    waiting.stay(8, 22)
    waiting.plan()
    assert set(waiting.planned()) == {"a", "b", "c"}
    quarters = [row.quarters for row in waiting.site.sql("SELECT quarters FROM charging_plans")]
    together = [sum(amps) for amps in zip(*quarters, strict=True)]
    assert max(together) <= 40 + len(quarters)
    cheap = together[8:16]
    assert min(cheap[1:-1]) >= 38, "all of the cheap time is used"


def test_a_car_is_not_stopped_or_started_for_next_to_nothing(waiting: Waiting) -> None:
    waiting.site.station("a")
    waiting.car("a")
    waiting.plan()
    assert waiting.planned() == {"a": 0}
    waiting.reads("a", (0, 0, 0))
    waiting.site.sql("UPDATE exchange_prices SET euros_per_mwh = 100")
    waiting.site.sql("UPDATE exchange_prices SET euros_per_mwh = 101 WHERE starts_at <= now()")
    waiting.plan()
    assert waiting.planned() == {"a": 0}, "it waits already"
    waiting.reads("a", (16, 16, 16))
    waiting.plan()
    assert waiting.planned() != {"a": 0}, "it charges already"


def test_a_site_that_is_gone_is_no_problem(waiting: Waiting) -> None:
    waiting.site.id = waiting.site.circuit
    waiting.plan()


def test_the_process_plans_until_it_is_stopped(waiting: Waiting, database_url: str) -> None:
    waiting.site.station("a")
    waiting.car("a")

    async def until(want: dict[str, int | None]) -> None:
        async with asyncio.timeout(10):
            while await asyncio.to_thread(waiting.planned) != want:  # noqa: ASYNC110
                await asyncio.sleep(0.05)

    async def work(_: Any) -> None:
        stop = asyncio.Event()
        settings = Settings(database_url=PostgresDsn(database_url))
        running = asyncio.create_task(plan(settings, stop))
        await until({"a": 0})
        # It hears at once that cars don't stay long.
        await asyncio.to_thread(waiting.stay, 1, 15)
        await until({"a": None})
        path = f"{waiting.site.base}/sites/{waiting.site.id}/stay"
        call = waiting.site.api.call
        await asyncio.to_thread(call, "PUT", path, {"stay": None}, waiting.site.token)
        await until({})
        stop.set()
        await running

    waiting.site.api.in_server(work)


def test_prices_nobody_knows_yet_are_guessed(api: Api, owner: Engine) -> None:
    now = datetime(2026, 12, 9, 10, 20, tzinfo=UTC)
    known = {}
    at = midnight(now, -7)
    while at < midnight(now, 1):
        known[at] = float(at.hour)
        at += QUARTER
    found = expected(known, now, 4 * 24)
    assert found[:4] == [10, 10, 10, 11]
    # Tomorrow as in the days before.
    assert found[-4:] == [9, 9, 9, 10]
    # Without a day like it, the mean of all.
    assert expected({quarter(now): 5.0}, now, 2) == [5, 5]
