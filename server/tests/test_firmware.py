"""New firmware for all stations of a model."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

import pytest

from chargeweave.commands import firmware_number
from chargeweave.firmware import Runner

from .conftest import Api
from .test_bulk import Fleet, fleet
from .test_gateway import BOOT_16, BOOT_201, Charger, Setup, setup

__all__ = ["fleet", "setup"]

WANTED = {
    "vendor": "Voltwerk",
    "model": "V2",
    "version": "2.0",
    "address": "https://files.example.com/v2-2.0.bin",
    "wait_hours": 1,
}
LATER = "now() - interval '61 minutes'"


class Campaign:
    def __init__(self, fleet: Fleet, **more: Any) -> None:
        self.fleet = fleet
        fleet.sql(
            "UPDATE stations SET vendor = 'Voltwerk', model = 'V2', firmware_version = '1.0'"
            " WHERE firmware_version IS NULL"
        )
        self.path = f"{fleet.base}/firmware-campaigns"
        self.id = self.call("POST", "", WANTED | more, 201)["id"]

    def call(self, method: str, path: str = "", body: Any = None, want: int = 200) -> Any:
        status, answer = self.fleet.api.call(method, self.path + path, body, self.fleet.token)
        assert status == want, answer
        return answer

    def do(self, what: str, want: int = 200) -> Any:
        return self.call("POST", f"/{self.id}/changes", {"do": what}, want)

    def look(self) -> Any:
        """How it is once the server has looked."""
        # The server looks by itself too. See test_bulk.py.
        done = "SELECT FROM firmware_campaigns FOR UPDATE"
        work: Callable[[Any], Awaitable[None]] = lambda sessions: Runner(sessions).go_on()  # noqa: E731
        self.fleet.sql(done)
        self.fleet.api.in_server(work)
        self.fleet.sql(done)
        return self.call("GET", f"/{self.id}")

    def counts(self) -> dict[str, int]:
        return dict(self.look()["counts"])

    def set(self, values: str, where: str = "status = 'asked'") -> None:
        self.fleet.sql(f"UPDATE firmware_updates SET {values} WHERE {where}")


def test_a_wave_follows_when_the_one_before_works(fleet: Fleet) -> None:
    campaign = Campaign(fleet, waves=[10, 60, 100], most_failures=1)
    assert campaign.counts() == {"asked": 3, "waiting": 22}
    assert campaign.counts() == {"asked": 3, "waiting": 22}
    campaign.set("status = 'installing'")
    assert campaign.look()["next_wave_at"] is None
    campaign.set("status = 'done'", "status = 'installing'")
    now = campaign.look()
    assert (now["counts"], now["wave"]) == ({"done": 3, "waiting": 22}, 0)
    assert now["next_wave_at"]
    fleet.sql(f"UPDATE firmware_campaigns SET wave_ended_at = {LATER}")
    now = campaign.look()
    assert (now["counts"], now["wave"]) == ({"done": 3, "asked": 12, "waiting": 10}, 1)
    assert now["next_wave_at"] is None

    # Whoever has the version already isn't asked.
    campaign.set("status = 'done'")
    fleet.sql("UPDATE stations SET firmware_version = '2.0'")
    campaign.look()
    fleet.sql(f"UPDATE firmware_campaigns SET wave_ended_at = {LATER}")
    now = campaign.look()
    assert now["counts"] == {"done": 25}
    assert now["finished_at"]
    assert campaign.do("go_on", 409)["code"] == "campaign_over"


def test_a_site_keeps_half_of_its_stations(fleet: Fleet) -> None:
    campaign = Campaign(fleet, waves=[100])
    assert campaign.counts() == {"asked": 13, "waiting": 12}
    campaign.set("status = 'done'")
    assert campaign.counts() == {"done": 13, "asked": 12}


def test_who_is_busy_or_not_connected_comes_later(fleet: Fleet) -> None:
    campaign = Campaign(fleet, waves=[100])
    fleet.sql("UPDATE stations SET connection_id = NULL WHERE name < 'S20'")
    fleet.sql(
        "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
        " SELECT organisation_id, id, 1, 1, 'charging' FROM stations WHERE name = 'S20'"
    )
    fleet.sql(
        "INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, started_at)"
        " SELECT organisation_id, id, '1', now() FROM stations WHERE name = 'S21'"
    )
    fleet.sql(
        "WITH told AS (INSERT INTO station_commands (organisation_id, station_id, command)"
        " SELECT organisation_id, id, '{}' FROM stations WHERE name = 'S22' RETURNING *)"
        " INSERT INTO reservations (id, organisation_id, station_id, evse, until)"
        " SELECT id, organisation_id, station_id, 1, now() + interval '1 hour' FROM told"
    )
    assert campaign.counts() == {"asked": 2, "waiting": 23}
    asked = campaign.call("GET", f"/{campaign.id}/stations?status=asked")
    assert sorted(station["name"] for station in asked) == ["S23", "S24"]
    fleet.sql("UPDATE connectors SET status = 'available'")
    fleet.sql("UPDATE charging_sessions SET ended_at = now()")
    fleet.sql("UPDATE reservations SET ended_at = now()")
    assert campaign.counts() == {"asked": 5, "waiting": 20}


def test_too_many_failures_pause_it(fleet: Fleet) -> None:
    campaign = Campaign(fleet, waves=[20, 100], most_failures=2, wait_hours=0)
    campaign.look()
    fleet.sql(
        "UPDATE station_commands SET status = 'rejected', answer = 'Rejected' WHERE id IN"
        " (SELECT command_id FROM firmware_updates WHERE status = 'asked' LIMIT 1)"
    )
    now = campaign.look()
    assert (now["counts"], now["paused_at"]) == ({"asked": 4, "failed": 1, "waiting": 20}, None)
    [refused] = campaign.call("GET", f"/{campaign.id}/stations?status=failed")
    assert (refused["failure"], refused["answer"]) == ("refused", "Rejected")

    # Some never come back, or come back without the new version.
    fleet.sql("UPDATE station_commands SET status = 'accepted' WHERE status = 'waiting'")
    fleet.sql(
        "UPDATE stations SET connection_id = NULL WHERE id IN"
        " (SELECT station_id FROM firmware_updates WHERE status = 'asked' LIMIT 1)"
    )
    campaign.set(f"asked_at = {LATER}")
    now = campaign.look()
    assert now["counts"] == {"failed": 5, "waiting": 20}
    assert now["paused_for"] == "failures"
    failed = campaign.call("GET", f"/{campaign.id}/stations?status=failed")
    assert sorted(one["failure"] for one in failed) == ["gone", *["old_version"] * 3, "refused"]
    assert campaign.counts() == {"failed": 5, "waiting": 20}

    # Somebody has looked at it. Only new failures count from now on.
    assert campaign.do("go_on")["paused_at"] is None
    now = campaign.look()
    assert (now["wave"], now["counts"]["failed"], now["paused_at"]) == (1, 5, None)
    assert now["counts"]["asked"] == 13
    assert campaign.do("try_again")["counts"] == {"asked": 13, "waiting": 12}


def test_the_last_ones_can_be_tried_again(fleet: Fleet) -> None:
    campaign = Campaign(fleet, waves=[100])
    campaign.look()
    fleet.sql("UPDATE firmware_updates SET status = 'failed', failure = 'download'")
    assert campaign.look()["finished_at"]
    again = campaign.do("try_again")
    assert (again["finished_at"], again["counts"]) == (None, {"waiting": 25})
    assert campaign.counts() == {"asked": 13, "waiting": 12}

    # Not after a newer one, whose firmware it would take away again.
    fleet.sql("UPDATE firmware_updates SET status = 'failed', failure = 'download'")
    assert campaign.look()["finished_at"]
    newer = Campaign(fleet, version="3.0")
    assert campaign.do("try_again", 409)["code"] == "campaign_over"
    fleet.sql(
        "UPDATE firmware_updates SET status = 'done', failure = NULL"
        f" WHERE campaign_id = '{newer.id}'"
    )
    assert newer.look()["finished_at"]
    assert campaign.do("try_again", 409)["code"] == "campaign_over"


def test_a_person_pauses_and_stops_it(fleet: Fleet) -> None:
    campaign = Campaign(fleet, waves=[20, 100], wait_hours=0)
    campaign.look()
    assert campaign.do("pause")["paused_for"] == "person"
    campaign.set("status = 'done'")
    assert campaign.counts() == {"done": 5, "waiting": 20}
    campaign.do("go_on")
    assert campaign.counts() == {"done": 5, "asked": 13, "waiting": 7}
    assert campaign.do("stop")["counts"] == {"done": 5, "asked": 13, "cancelled": 7}
    assert campaign.look()["finished_at"] is None
    assert campaign.do("go_on", 409)["code"] == "campaign_over"
    campaign.set("status = 'done'")
    assert campaign.look()["finished_at"]
    log = fleet.api.call("GET", f"{fleet.base}/audit-log?limit=4", token=fleet.token)[1]
    assert [entry["action"] for entry in log] == [
        "firmware.stopped",
        "firmware.went_on",
        "firmware.paused",
        "firmware.started",
    ]
    assert log[3]["details"] == {"name": "V2", "version": "2.0", "count": "25"}


def test_what_can_be_started(fleet: Fleet) -> None:
    campaign = Campaign(fleet)
    models = fleet.api.call("GET", f"{fleet.base}/firmware", token=fleet.token)[1]
    versions = [{"version": "1.0", "stations": 25}]
    assert models == [{"vendor": "Voltwerk", "model": "V2", "versions": versions}]
    assert campaign.call("POST", "", WANTED, 409)["code"] == "campaign_running"
    wrong: dict[str, Any]
    for wrong in (
        {"address": "https://mira:secret@files.example.com/x.bin"},
        {"address": "file:///etc/passwd"},
        {"waves": [50, 10, 100]},
        {"waves": [10, 50]},
        {"waves": []},
    ):
        campaign.call("POST", "", WANTED | wrong, 422)
    for nothing in ({"model": "V3"}, {"version": "1.0"}):
        answer = campaign.call("POST", "", WANTED | nothing, 409)
        assert answer["code"] == "nothing_to_update"
    assert [one["id"] for one in campaign.call("GET")] == [campaign.id]


@pytest.mark.parametrize("version", ["1.6", "2.0.1", "2.1"])
def test_a_station_gets_it_and_comes_back(setup: Setup, version: str) -> None:
    boot: Any = BOOT_16 if version == "1.6" else BOOT_201
    station = boot if version == "1.6" else boot["chargingStation"]
    vendor = station["chargePointVendor" if version == "1.6" else "vendorName"]
    model = station["chargePointModel" if version == "1.6" else "model"]
    new = {**station, "firmwareVersion": "9.0"}
    again = new if version == "1.6" else {**boot, "chargingStation": new}
    api: Api = setup.api

    async def ask(method: str, path: str, body: Any = None) -> Any:
        return (await asyncio.to_thread(api.call, method, setup.base + path, body, setup.token))[1]

    async def scenario() -> None:
        async with setup.connect(f"ocpp{version}") as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", boot)
            body = WANTED | {"vendor": vendor, "model": model, "version": "9.0"}
            campaign = await ask("POST", "/firmware-campaigns", body)
            path = f"/firmware-campaigns/{campaign['id']}"

            async def told(action: str) -> Any:
                while True:
                    message = json.loads(await asyncio.wait_for(socket.recv(), 8))
                    if message[0] == 2 and message[2] == action:
                        return message
                    if message[0] == 2:
                        await socket.send(json.dumps([4, message[1], "NotSupported", "", {}]))

            message = await told("UpdateFirmware")
            request = message[3]
            place = request if version == "1.6" else request["firmware"]
            assert place["location"] == WANTED["address"]
            answer = {} if version == "1.6" else {"status": "Accepted"}
            await socket.send(json.dumps([3, message[1], answer]))

            async def say(status: str, number: int | None = None) -> Any:
                more = {} if version == "1.6" else {"requestId": number or request["requestId"]}
                await charger.call("FirmwareStatusNotification", {"status": status, **more})
                [now] = await ask("GET", f"{path}/stations")
                return now["status"], now["failure"], now["answer"]

            assert await say("Downloading") == ("downloading", None, "Downloading")
            if version != "1.6":
                # About another update.
                assert (await say("DownloadFailed", 1))[0] == "downloading"
            assert (await say("Installed"))[0] == "installing"
            assert (await say("InstallationFailed")) == ("failed", "install", "InstallationFailed")
            # It worked in the end.
            await charger.call("BootNotification", again)
            [now] = await ask("GET", f"{path}/stations")
            assert (now["status"], now["failure"]) == ("done", None)
            assert now["firmware_version"] == "9.0"

    setup.run(scenario)


def test_the_number_of_an_update_fits_into_ocpp() -> None:
    assert 0 <= firmware_number(UUID(int=2**128 - 1)) < 2**31
