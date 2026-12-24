"""One command for many stations, a few at a time."""

import asyncio
import json
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave import bulk
from chargeweave.bulk import AT_ONCE, Runner

from .conftest import Api
from .test_gateway import BOOT_16, Charger, Setup, setup

__all__ = ["setup"]


@dataclass
class Fleet:
    """An organisation with stations that seem to be connected, but to no gateway."""

    api: Api
    owner: Engine
    token: str
    base: str
    stations: list[str]

    def sql(self, statement: str, **values: Any) -> None:
        with self.owner.begin() as db:
            db.execute(text(statement), values)

    def tell(self, command: dict[str, Any], stations: list[str]) -> Any:
        body = {"command": command, "station_ids": stations}
        status, answer = self.api.call("POST", f"{self.base}/bulk-commands", body, self.token)
        assert status == 202, answer
        return answer

    def go_on(self) -> None:
        # The server looks every second too, and who comes second leaves it to the first. So this
        # waits for one that began before, and for one that got ahead.
        done = "SELECT FROM bulk_commands FOR UPDATE"
        work: Callable[[Any], Awaitable[None]] = lambda sessions: Runner(sessions).go_on()  # noqa: E731
        self.sql(done)
        self.api.in_server(work)
        self.sql(done)

    def get(self, path: str) -> Any:
        status, answer = self.api.call("GET", f"{self.base}/bulk-commands{path}", token=self.token)
        assert status == 200
        return answer

    def counts(self, told: Any) -> dict[str, int]:
        self.go_on()
        return dict(self.get(f"/{told['id']}")["counts"])


@pytest.fixture
def fleet(api: Api, owner: Engine) -> Fleet:
    token = api.account("mira@example.com")
    base = f"/organisations/{api.organisation(token)}"
    site = api.post(f"{base}/sites", 201, token, name="Harbour", address="Kiel")["id"]
    stations = [
        api.post(f"{base}/sites/{site}/stations", 201, token, name=f"S{n:02}", identity=f"S{n}")
        for n in range(25)
    ]
    fleet = Fleet(api, owner, token, base, [station["id"] for station in stations])
    fleet.sql("UPDATE stations SET connection_id = uuidv7(), last_seen_at = now()")
    return fleet


RESTART = {"kind": "restart", "at_once": False}


def test_a_few_at_a_time(fleet: Fleet) -> None:
    told = fleet.tell(RESTART, fleet.stations)
    assert (told["command"], told["asked_by"]) == (RESTART, "Mira")
    assert sum(told["counts"].values()) == 25
    # However often the server looks, no more are on their way.
    fleet.go_on()
    assert fleet.counts(told) == {"waiting": AT_ONCE, "queued": 15}
    fleet.sql("UPDATE station_commands SET status = 'accepted' WHERE status = 'waiting'")
    assert fleet.counts(told) == {"accepted": 10, "waiting": 10, "queued": 5}
    fleet.sql("UPDATE station_commands SET status = 'rejected' WHERE status = 'waiting'")
    assert fleet.counts(told) == {"accepted": 10, "rejected": 10, "waiting": 5}
    assert fleet.get("")[0]["finished_at"] is None
    fleet.sql("UPDATE station_commands SET status = 'accepted' WHERE status = 'waiting'")
    assert fleet.counts(told) == {"accepted": 15, "rejected": 10}
    assert fleet.get("")[0]["finished_at"]
    # In the order of the page they were chosen on.
    names = [f"S{n:02}" for n in range(25)]
    path = f"/{told['id']}/stations"
    assert [row["name"] for row in fleet.get(path)] == names
    refused = fleet.get(f"{path}?status=rejected&status=offline&limit=6")
    assert [row["name"] for row in refused] == names[10:16]
    rest = fleet.get(f"{path}?status=rejected&after={refused[-1]['station_id']}")
    assert [row["name"] for row in rest] == names[16:20]


def test_stopping_leaves_out_who_still_waits_for_their_turn(fleet: Fleet) -> None:
    told = fleet.tell(RESTART, fleet.stations)
    fleet.go_on()
    stop = f"{fleet.base}/bulk-commands/{told['id']}/stop"
    for _ in range(2):
        assert fleet.api.call("POST", stop, token=fleet.token)[0] == 204
    assert fleet.counts(told) == {"waiting": 10, "cancelled": 15}
    stopped = fleet.get(f"/{told['id']}")
    assert stopped["stopped_at"]
    assert stopped["finished_at"] is None  # ten are still on their way
    fleet.sql("UPDATE station_commands SET status = 'accepted' WHERE status = 'waiting'")
    assert fleet.counts(told) == {"accepted": 10, "cancelled": 15}
    assert fleet.get(f"/{told['id']}")["finished_at"]


def test_who_is_not_connected_takes_no_place(fleet: Fleet) -> None:
    fleet.sql("UPDATE stations SET connection_id = NULL WHERE name < 'S20'")
    told = fleet.tell({"kind": "set_availability", "available": False}, fleet.stations)
    assert told["command"] == {"kind": "set_availability", "available": False, "evse": None}
    assert fleet.counts(told) == {"offline": 20, "waiting": 5}


def test_a_command_that_got_lost_does_not_hold_up_the_others(fleet: Fleet) -> None:
    told = fleet.tell(RESTART, fleet.stations)
    fleet.go_on()
    fleet.sql(
        "UPDATE station_commands SET created_at = now() - interval '31 seconds'"
        " WHERE status = 'waiting'"
    )
    assert fleet.counts(told) == {"unanswered": 10, "waiting": 10, "queued": 5}
    # Once sent, the station has time to answer.
    fleet.sql(
        "UPDATE station_commands SET status = 'sent', created_at = now() - interval '31 seconds'"
        " WHERE status = 'waiting'"
    )
    assert fleet.counts(told) == {"unanswered": 10, "sent": 10, "queued": 5}


def test_only_own_stations_and_only_some_commands(fleet: Fleet) -> None:
    path = f"{fleet.base}/bulk-commands"
    other = fleet.api.organisation(fleet.token, "Other")
    base = f"/organisations/{other}"
    site = fleet.api.post(f"{base}/sites", 201, fleet.token, name="Far", address="Kiel")["id"]
    far = fleet.api.post(
        f"{base}/sites/{site}/stations", 201, fleet.token, name="Far", identity="F"
    )["id"]
    for command, stations, want in (
        (RESTART, [fleet.stations[0], far], 404),
        (RESTART, [], 422),
        ({"kind": "start", "evse": 1}, fleet.stations, 422),
        ({"kind": "unlock", "evse": 1}, fleet.stations, 422),
    ):
        body = {"command": command, "station_ids": stations}
        assert fleet.api.call("POST", path, body, fleet.token)[0] == want
    assert fleet.get("") == []


def test_it_is_written_down_once(fleet: Fleet) -> None:
    fleet.tell(RESTART, [*fleet.stations, fleet.stations[0]])
    log = fleet.api.call("GET", f"{fleet.base}/audit-log?limit=1", token=fleet.token)[1]
    assert log[0]["action"] == "stations.commanded"
    assert log[0]["details"] == {"count": "25", "command": "restart"}


def test_it_reaches_the_station_and_brings_back_the_answer(setup: Setup) -> None:
    async def call(method: str, path: str, body: Any = None) -> Any:
        answer = await asyncio.to_thread(setup.api.call, method, path, body, setup.token)
        return answer[1]

    async def scenario() -> None:
        async with setup.connect() as socket:
            await Charger(socket).call("BootNotification", BOOT_16)
            path = f"{setup.base}/bulk-commands"
            body = {
                "command": {"kind": "restart", "at_once": True},
                "station_ids": [setup.station["id"]],
            }
            told = await call("POST", path, body)
            asked: list[Any] = []
            while not asked or asked[2] != "Reset":
                asked = json.loads(await asyncio.wait_for(socket.recv(), 5))
                if asked[0] == 2 and asked[2] != "Reset":
                    await socket.send(json.dumps([4, asked[1], "NotSupported", "", {}]))
            assert asked[3] == {"type": "Hard"}
            await socket.send(json.dumps([3, asked[1], {"status": "Accepted"}]))
            for _ in range(50):
                now = await call("GET", f"{path}/{told['id']}")
                if now["finished_at"]:
                    break
                await asyncio.sleep(0.1)
            assert now["counts"] == {"accepted": 1}
            [row] = await call("GET", f"{path}/{told['id']}/stations")
            assert (row["status"], row["answer"]) == ("accepted", "Accepted")

    setup.run(scenario)


def test_one_that_is_broken_does_not_hold_up_the_others(
    fleet: Fleet, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken, fine = (fleet.tell(RESTART, fleet.stations[:3]) for _ in range(2))
    fleet.sql("UPDATE station_commands SET status = 'queued'")
    go_on = bulk._go_on

    async def sometimes(db: Any, organisation_id: Any, bulk_id: Any) -> None:
        if str(bulk_id) == broken["id"]:
            raise RuntimeError("something nobody thought of")
        await go_on(db, organisation_id, bulk_id)

    monkeypatch.setattr(bulk, "_go_on", sometimes)
    assert fleet.counts(fine) == {"waiting": 3}


def test_two_servers_do_not_send_more_together(fleet: Fleet) -> None:
    told = fleet.tell(RESTART, fleet.stations)

    async def both(sessions: Any) -> None:
        await asyncio.gather(*(Runner(sessions).go_on() for _ in range(5)))

    fleet.api.in_server(both)
    assert Counter(fleet.counts(told)) == {"waiting": 10, "queued": 15}
