"""Cars give something back, never more than the site takes or a circuit carries."""

import asyncio
import json
import random
from collections.abc import Hashable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.models import ChargingSession, ReturnOrder
from chargeweave.optimising import VOLTS
from chargeweave.returning import (
    AFTER_REFUSAL,
    ASK_AGAIN,
    GOOD_FOR,
    MARGIN,
    Giver,
    ask_back,
    gives,
    is_news,
    may_ask,
    share_returns,
)
from chargeweave.sharing import LEAST, Circuit, Load, Phase, overloaded

from .test_balancing import site
from .test_gateway import BOOT_201, Charger, Setup, setup
from .test_limits import in_database
from .test_waiting import CHEAP, USUAL, Waiting, waiting

__all__ = ["setup", "site", "waiting"]

ALL: frozenset[Phase] = frozenset({"L1", "L2", "L3"})
L1: frozenset[Phase] = frozenset({"L1"})
NOW = datetime(2026, 12, 25, 12, tzinfo=UTC)


def test_who_gives_how_much() -> None:
    main: dict[Hashable, Circuit] = {"main": Circuit(40), "row": Circuit(20, "main")}
    a, b = Giver("main", ALL, 16), Giver("row", ALL, 16)
    enough = 1e6
    assert share_returns(main, {"a": a, "b": b}, enough) == {"a": 16, "b": 16}
    # The site takes 14 kW: a gives 11 of them, and what is left is too little for b.
    assert share_returns(main, {"a": a, "b": b}, 14_000) == {"a": 16, "b": 0}
    assert share_returns(main, {"a": a, "b": b}, 16_000) == {"a": 16, "b": 7}
    assert share_returns(main, {"a": a}, 0) == {"a": 0}
    assert share_returns(main, {"a": a}, -5_000) == {"a": 0}
    # The fuse of the row.
    row = {"b": b, "c": Giver("row", L1, 32)}
    assert share_returns(main, row, enough) == {"b": 16, "c": 0}


def test_less_comes_before_more() -> None:
    main: dict[Hashable, Circuit] = {"main": Circuit(40)}
    a, b = Giver("main", ALL, 0, now=16), Giver("main", ALL, 16)
    assert share_returns(main, {"a": a, "b": b}, 12_000) == {"a": 0, "b": 0}, "a hasn't stopped yet"
    assert share_returns(main, {"b": b}, 12_000) == {"b": 16}
    # Who gives already goes on.
    a, b = Giver("main", ALL, 16), Giver("main", ALL, 16, now=16)
    assert share_returns(main, {"a": a, "b": b}, 12_000) == {"a": 0, "b": 16}


@settings(max_examples=300, deadline=None)
@given(st.integers(0, 2**32))
def test_never_more_than_the_site_takes_or_a_circuit_carries(seed: int) -> None:
    """While stations are slow to answer, and as long as the site takes the same."""
    chance = random.Random(seed)  # noqa: S311
    circuits: dict[Hashable, Circuit] = {"main": Circuit(chance.randint(20, 80))}
    for name in ("left", "right"):
        circuits[name] = Circuit(chance.randint(10, 60), "main")
    phases = [ALL, L1, frozenset[Phase]({"L2"}), frozenset[Phase]({"L1", "L3"})]
    cars = {
        number: (chance.choice(list(circuits)), chance.choice(phases))
        for number in range(chance.randint(1, 6))
    }
    watts = chance.uniform(0, 60_000)
    really = dict.fromkeys(cars, 0)
    asked: dict[int, int] = {}
    for _ in range(30):
        givers = {
            id: Giver(*car, chance.choice([0, 0, 10, 16, 32]), max(really[id], asked.get(id, 0)))
            for id, car in cars.items()
        }
        share = share_returns(circuits, givers, watts)
        assert all(amps == 0 or amps >= LEAST for amps in share.values())
        for id, amps in share.items():
            if amps != givers[id].now or id in asked:
                asked[id] = amps
            if id in asked and chance.random() < 0.5:
                really[id] = asked.pop(id)
            loads = [Load(*cars[one], given) for one, given in really.items()]
            assert not overloaded(circuits, loads)
            total = sum(given * VOLTS * len(cars[one][1]) for one, given in really.items())
            assert total <= watts


def order(**changes: Any) -> ReturnOrder:
    known = {
        "amps": 16,
        "before_amps": 0,
        "until": NOW + GOOD_FOR,
        "asked_at": NOW,
        "told_at": NOW,
        "refusal": None,
    }
    return ReturnOrder(**(known | changes))


def test_what_a_car_may_be_giving() -> None:
    assert gives(None, NOW) == 0
    assert gives(order(), NOW) == 16
    assert gives(order(), NOW + GOOD_FOR + MARGIN) == 0
    # Until the station has answered, the old order may count, and so may the new one.
    assert gives(order(told_at=None, amps=8, before_amps=16), NOW) == 16
    assert gives(order(told_at=None, amps=16, before_amps=8), NOW) == 16
    assert gives(order(refusal="Rejected"), NOW) == 0
    assert gives(order(refusal="Rejected", before_amps=8), NOW) == 8


def test_when_a_station_is_asked() -> None:
    assert not is_news(None, 0, NOW)
    assert is_news(None, 10, NOW)
    assert not is_news(order(), 16, NOW)
    assert not is_news(order(), 17, NOW), "for one amp it isn't worth it"
    assert is_news(order(), 18, NOW)
    assert is_news(order(), 15, NOW), "less is never put off"
    assert is_news(order(), 16, NOW + timedelta(minutes=6)), "it would run out"
    assert is_news(order(told_at=None), 16, NOW + ASK_AGAIN), "it hasn't answered"
    assert is_news(order(refusal="Rejected", before_amps=8), 0, NOW)
    assert not may_ask(order(refusal="Rejected"), NOW)
    assert may_ask(order(refusal="Rejected"), NOW + AFTER_REFUSAL)


class Depot:
    """A van that leaves in ten hours and may give something back, and another car."""

    def __init__(self, waiting: Waiting) -> None:
        self.waiting, self.site = waiting, waiting.site
        site = self.site
        self.van = site.api.post(
            f"{site.base}/vehicles", 201, site.token, name="Van", battery_kwh=75, keeps_percent=40
        )["id"]
        leaves = waiting.now + timedelta(hours=10)
        site.sql("UPDATE charging_sessions SET leaves_at = :at, wanted_kwh = 10", at=leaves)
        for name in ("van", "other"):
            site.station(name)
            waiting.car(name)
        waiting.alter(
            "van",
            f"vehicle_id = '{self.van}', soc = 80, can_return_w = 11040,"
            f" leaves_at = '{leaves.isoformat()}', wanted_kwh = 5",
        )
        # Somebody who has to go right away.
        waiting.alter(
            "other", f"power_w = 11040, leaves_at = '{waiting.now.isoformat()}', wanted_kwh = 40"
        )

    def look(self) -> list[tuple[int, int]]:
        """The orders after another look, with what the station may have done before."""
        self.site.settle()
        rows = self.site.sql("SELECT amps, watts, before_amps, told_at FROM return_orders")
        return [(row.amps, row.before_amps) for row in rows]

    def agree(self) -> None:
        self.site.sql("UPDATE return_orders SET told_at = now(), before_amps = 0")

    def returns(self) -> dict[str, int]:
        rows = self.site.sql(
            "SELECT name, returns FROM charging_plans"
            " JOIN charging_sessions ON charging_sessions.id = session_id"
            " JOIN stations ON stations.id = station_id"
        )
        return {row.name: row.returns for row in rows}


@pytest.fixture
def depot(waiting: Waiting) -> Depot:
    return Depot(waiting)


def test_a_van_gives_back_what_another_car_takes(depot: Depot) -> None:
    depot.waiting.plan()
    assert depot.returns()["van"] == 16
    # The other takes 11,040 W, and a little of that is kept.
    assert depot.look() == [(15, 0)]
    assert depot.look() == [(15, 0)], "it isn't asked twice"
    depot.agree()
    site = depot.site
    depot.waiting.alter("van", "returned_w = 10350, amps = ARRAY[0, 0, 0], power_w = 0")
    path = f"{site.base}/sites/{site.id}/power"
    power = site.api.call("GET", path, token=site.token)[1]
    states = {point["station_id"]: point for point in power["points"]}
    van = states[site.stations["van"]]
    assert (van["state"], van["amps"]) == ("gives", [-15, -15, -15])
    assert power["circuits"][0]["used"] == [1, 1, 1]
    [reason] = site.sql(
        "SELECT reason, power_reasons.amps FROM power_reasons"
        " JOIN charging_sessions ON id = session_id"
        " WHERE vehicle_id IS NOT NULL ORDER BY at DESC LIMIT 1"
    )
    assert tuple(reason) == ("gives", 15)

    # The other car takes less, and then nothing.
    depot.waiting.alter("other", "power_w = 6000")
    assert depot.look() == [(7, 15)]
    depot.waiting.alter("other", "measured_at = now() - interval '5 minutes'")
    assert depot.look() == [(0, 15)], "nobody has heard from it"


def test_it_covers_the_building_but_not_what_the_sun_does(depot: Depot) -> None:
    site = depot.site
    depot.waiting.plan()
    circuit = f"{site.base}/circuits/{site.circuit}/building"
    assert site.api.call("PUT", circuit, {"amps": 10}, site.token)[0] == 200
    depot.waiting.alter("other", "power_w = 0, amps = ARRAY[0, 0, 0]")

    def building(amps: float) -> None:
        site.sql("DELETE FROM building_readings")
        site.sql(
            "INSERT INTO building_readings (organisation_id, circuit_id, amps)"
            " SELECT organisation_id, id, ARRAY[:amps, :amps, :amps]::numeric[] FROM circuits",
            amps=amps,
        )

    building(-5)
    assert depot.look() == []
    building(9)
    assert depot.look() == [(8, 0)]


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ("can_return_w = NULL", "nobody knows whether it can"),
        ("can_return_w = 3000", "too little to begin with"),
        ("soc = NULL", "nobody knows how full it is"),
        ("soc = 40", "it keeps so much"),
        ("vehicle_id = NULL", "a guest's car"),
        ("leaves_at = now() + interval '1 hour', wanted_kwh = 15", "it needs the time"),
        ("leaves_at = NULL, wanted_kwh = NULL", "nobody said when it leaves"),
    ],
)
def test_who_gives_nothing_back(depot: Depot, change: str, why: str) -> None:
    depot.waiting.alter("van", change)
    depot.waiting.plan()
    assert not depot.returns().get("van"), why
    assert depot.look() == []


def test_nobody_gives_unless_the_owner_wants_it(depot: Depot) -> None:
    site = depot.site
    path = f"{site.base}/vehicles/{depot.van}"
    body = {"name": "Van", "battery_kwh": 75, "keeps_percent": None}
    assert site.api.call("PUT", path, body, site.token)[0] == 200
    depot.waiting.plan()
    assert not depot.returns().get("van")
    body = {"name": "Van", "keeps_percent": 40}
    status, problem = site.api.call("PUT", path, body, site.token)
    assert (status, problem["code"]) == (409, "battery_size_unknown")


def test_it_stops_when_electricity_is_cheap(depot: Depot) -> None:
    depot.waiting.plan()
    assert depot.look() == [(15, 0)]
    depot.site.sql("UPDATE exchange_prices SET euros_per_mwh = :all", all=USUAL)
    depot.waiting.plan()
    assert depot.returns()["van"] == 0
    # It hasn't answered yet, so it may have begun.
    assert depot.look() == [(0, 15)]
    depot.agree()
    assert depot.look() == [(0, 0)]
    assert CHEAP < USUAL


def test_a_station_that_is_gone_is_told_to_stop(depot: Depot) -> None:
    depot.waiting.plan()
    depot.look()
    depot.agree()
    depot.site.sql("UPDATE stations SET connection_id = NULL WHERE name = 'van'")
    assert depot.look() == [(0, 15)]


def test_a_station_that_refuses_is_left_alone(depot: Depot) -> None:
    depot.waiting.plan()
    depot.look()
    depot.site.sql("UPDATE return_orders SET told_at = now(), refusal = 'Rejected'")
    depot.look()
    assert depot.site.sql("SELECT refusal FROM return_orders")[0].refusal == "Rejected"
    depot.site.sql("UPDATE return_orders SET told_at = now() - interval '11 minutes'")
    depot.look()
    assert depot.site.sql("SELECT refusal FROM return_orders")[0].refusal is None


NEEDS = {
    "evseId": 1,
    "chargingNeeds": {
        "requestedEnergyTransfer": "AC_BPT",
        "v2xChargingParameters": {"maxDischargePower": 11000},
    },
}
STARTED = {
    "eventType": "Started",
    "timestamp": "2026-12-23T10:00:00Z",
    "triggerReason": "Authorized",
    "seqNo": 0,
    "transactionInfo": {"transactionId": "tx-1", "chargingState": "Charging"},
    "evse": {"id": 1, "connectorId": 1},
}


class Van:
    """The card of the station's setup belongs to a van that may give something back."""

    def __init__(self, setup: Setup, keeps_percent: int | None = 40) -> None:
        self.setup = setup
        van = setup.api.post(
            f"{setup.base}/vehicles",
            201,
            setup.token,
            name="Van",
            battery_kwh=75,
            keeps_percent=keeps_percent,
        )
        self.sql("UPDATE cards SET vehicle_id = :van", van=van["id"])

    def sql(self, statement: str, **values: Any) -> list[Any]:
        with self.setup.owner.begin() as db:
            found = db.execute(text(statement), values)
            return list(found) if found.returns_rows else []

    async def can_return(self, watts: int | None) -> None:
        rows = await asyncio.to_thread(self.sql, "SELECT can_return_w FROM charging_sessions")
        assert [row.can_return_w for row in rows] == [watts]

    async def ask(self, amps: int) -> None:
        async def do(db: AsyncSession, organisation: UUID, station: UUID) -> None:
            session = await db.scalar(select(ChargingSession))
            assert session
            await ask_back(db, session, amps, amps * 690, datetime.now(UTC))

        await in_database(self.setup, do)

    async def told(self, **expected: Any) -> None:
        async with asyncio.timeout(5):
            while True:
                query = "SELECT * FROM return_orders WHERE told_at IS NOT NULL"
                rows = await asyncio.to_thread(self.sql, query)
                if rows and all(getattr(rows[0], name) == it for name, it in expected.items()):
                    return
                await asyncio.sleep(0.02)


async def asked(charger: Charger, answer: str) -> tuple[str, dict[str, Any]]:
    """What the station is asked for next, apart from its settings."""
    while True:
        _, id, action, payload = json.loads(await asyncio.wait_for(charger.socket.recv(), 5))
        if action in {"SetChargingProfile", "ClearChargingProfile"}:
            await charger.socket.send(json.dumps([3, id, {"status": answer}]))
            return action, payload
        await charger.socket.send(json.dumps([4, id, "NotSupported", "", {}]))


@pytest.mark.parametrize(("keeps", "both"), [(40, True), (None, False)])
def test_only_a_car_that_may_is_allowed_to(setup: Setup, keeps: int | None, both: bool) -> None:
    Van(setup, keeps)

    async def scenario() -> None:
        card = {"idToken": {"idToken": "04a1", "type": "ISO14443"}}
        async with setup.connect("ocpp2.1") as socket:
            answer = await Charger(socket).call("Authorize", card)
            assert answer["idTokenInfo"]["status"] == "Accepted"
            allowed = answer.get("allowedEnergyTransfer")
            # Naming any leaves out the others, so the usual ones have to be there too.
            assert (allowed is not None) == both
            assert not both or {"AC_three_phase", "DC", "AC_BPT", "DC_BPT"} <= set(allowed)
            stranger = {"idToken": {"idToken": "NOBODY", "type": "ISO14443"}}
            assert "allowedEnergyTransfer" not in await Charger(socket).call("Authorize", stranger)
        async with setup.connect("ocpp2.0.1") as socket:
            answer = await Charger(socket).call("Authorize", card)
            assert "allowedEnergyTransfer" not in answer

    setup.run(scenario)


def test_a_car_says_what_it_can_give(setup: Setup) -> None:
    van = Van(setup)

    async def scenario() -> None:
        async with setup.connect("ocpp2.1") as socket:
            charger = Charger(socket)
            # Before its session begins, and then during it.
            answer = await charger.call("NotifyEVChargingNeeds", NEEDS)
            assert answer == {"status": "NoChargingProfile"}
            await charger.call("TransactionEvent", STARTED)
            await van.can_return(11000)
            each = {"maxDischargePower": 2000, "maxDischargePower_L2": 1500}
            both_ways = {"requestedEnergyTransfer": "AC_BPT", "v2xChargingParameters": each}
            await charger.call("NotifyEVChargingNeeds", NEEDS | {"chargingNeeds": both_ways})
            await van.can_return(3500)
            only = {"requestedEnergyTransfer": "AC_three_phase"}
            await charger.call("NotifyEVChargingNeeds", NEEDS | {"chargingNeeds": only})
            await van.can_return(0)

    setup.run(scenario)


def test_what_a_car_said_that_left_again_is_forgotten(setup: Setup) -> None:
    van = Van(setup)

    async def scenario() -> None:
        async with setup.connect("ocpp2.1") as socket:
            charger = Charger(socket)
            await charger.call("NotifyEVChargingNeeds", NEEDS)
            free = {
                "timestamp": "2026-12-23T09:59:00Z",
                "connectorStatus": "Available",
                "evseId": 1,
                "connectorId": 1,
            }
            await charger.call("StatusNotification", free)
            await charger.call("TransactionEvent", STARTED)
            await van.can_return(None)

    setup.run(scenario)


def test_the_station_is_asked_and_told_to_stop(setup: Setup) -> None:
    van = Van(setup)

    async def scenario() -> None:
        async with setup.connect("ocpp2.1") as socket:
            charger = Charger(socket)
            await charger.call("TransactionEvent", STARTED)
            await van.ask(10)
            action, payload = await asked(charger, "Accepted")
            profile = payload["chargingProfile"]
            assert (action, payload["evseId"]) == ("SetChargingProfile", 1)
            assert profile["chargingProfilePurpose"] == "TxProfile"
            assert (profile["transactionId"], profile["maxOfflineDuration"]) == ("tx-1", 60)
            [schedule] = profile["chargingSchedule"]
            assert schedule["chargingRateUnit"] == "W"
            assert schedule["chargingSchedulePeriod"] == [
                {"startPeriod": 0, "operationMode": "CentralSetpoint", "setpoint": -6900}
            ]
            await van.told(amps=10, refusal=None, before_amps=0)

            # More than it can: what it was asked for before goes on.
            await van.ask(16)
            await asked(charger, "Rejected")
            await van.told(amps=16, refusal="Rejected", before_amps=10)
            await van.ask(0)
            action, payload = await asked(charger, "Accepted")
            assert (action, payload["chargingProfileId"]) == ("ClearChargingProfile", profile["id"])
            await van.told(amps=0, refusal=None, before_amps=0)

    setup.run(scenario)


def test_it_hears_the_order_again_when_it_comes_back(setup: Setup) -> None:
    van = Van(setup)

    async def scenario() -> None:
        async with setup.connect("ocpp2.1") as socket:
            charger = Charger(socket)
            await charger.call("TransactionEvent", STARTED)
            await van.ask(10)
            await asked(charger, "Accepted")
            await van.told(amps=10)
        async with setup.connect("ocpp2.1") as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", BOOT_201)
            action, _ = await asked(charger, "Accepted")
            assert action == "SetChargingProfile"

    setup.run(scenario)


def test_older_stations_can_not(setup: Setup) -> None:
    van = Van(setup)

    async def scenario() -> None:
        async with setup.connect("ocpp2.0.1") as socket:
            await Charger(socket).call("TransactionEvent", STARTED)
            await van.ask(10)
            await van.told(refusal="NotSupported")

    setup.run(scenario)
