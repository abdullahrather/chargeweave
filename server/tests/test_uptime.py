"""What stations report becomes downtimes, and downtimes become the uptime of a month."""

import asyncio
import csv
import io
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave.inventory import SILENCE

from .conftest import Api
from .test_alarms import Network
from .test_gateway import BOOT_16, Charger, Setup, setup

__all__ = ["setup"]

HOUR = 3600
# January has 31 days, and no change of the clocks.
JANUARY = 31 * 24 * HOUR


@pytest.fixture
def network(api: Api, owner: Engine) -> Network:
    token = api.account("mira@example.com")
    network = Network(api, owner, token, f"/organisations/{api.organisation(token)}")
    network.station("One")
    network.connector("One", "available", 0)
    network.sql("DELETE FROM downtimes")
    known(network, "2026-01-01T00:00+01:00")
    return network


def known(network: Network, since: str) -> None:
    network.sql("UPDATE connectors SET known_since = CAST(:since AS timestamptz)", since=since)


def down(
    network: Network,
    began: str,
    ended: str | None,
    *,
    evse: int = 0,
    connector: int = 0,
    state: str = "offline",
    station: str = "One",
) -> None:
    network.sql(
        "INSERT INTO downtimes"
        " (organisation_id, station_id, evse, connector, state, began_at, ended_at)"
        " SELECT organisation_id, id, :evse, :connector, :state, CAST(:began AS timestamptz),"
        " CAST(:ended AS timestamptz) FROM stations WHERE id = :id",
        id=network.stations[station],
        evse=evse,
        connector=connector,
        state=state,
        began=began,
        ended=ended,
    )


def planned(network: Network, begins: str, ends: str, station: str | None = None) -> None:
    network.sql(
        "INSERT INTO maintenance"
        " (organisation_id, site_id, station_id, begins_at, ends_at, reason)"
        " SELECT organisation_id, id, CAST(:station AS uuid), CAST(:begins AS timestamptz),"
        " CAST(:ends AS timestamptz), 'New cable' FROM sites WHERE id = :site",
        site=network.sites["Harbour"],
        station=network.stations[station] if station else None,
        begins=begins,
        ends=ends,
    )


def get(network: Network, path: str, status: int = 200) -> Any:
    answer = network.api.call("GET", f"{network.base}{path}", token=network.token)
    assert answer[0] == status, answer
    return answer[1]


def measured(network: Network, month: str = "2026-01") -> tuple[int, int, int]:
    found = get(network, f"/uptime?month={month}")
    return found["up_seconds"], found["down_seconds"], found["maintenance_seconds"]


def noted(network: Network) -> list[tuple[Any, ...]]:
    with network.owner.connect() as db:
        rows = db.execute(
            text(
                "SELECT evse, connector, state, error, ended_at IS NULL AS open"
                " FROM downtimes ORDER BY id"
            )
        )
        return [tuple(row) for row in rows]


def test_a_month_without_trouble_is_all_up(network: Network) -> None:
    found = get(network, "/uptime?month=2026-01")
    assert (found["points"], found["up_seconds"], found["percent"]) == (1, JANUARY, "100.00")
    [site] = found["sites"]
    assert (site["site"], site["points"], site["percent"]) == ("Harbour", 1, "100.00")


def test_months_are_those_of_the_clock_in_germany(network: Network) -> None:
    # The last hour of December there, and the first of January.
    down(network, "2025-12-31T22:00Z", "2026-01-01T00:00Z")
    known(network, "2025-12-01T00:00Z")
    assert measured(network, "2026-01")[1] == HOUR
    assert measured(network, "2025-12")[1] == HOUR
    # The clocks go forward in March.
    assert sum(measured(network, "2026-03")) == (31 * 24 - 1) * HOUR


def test_what_overlaps_counts_once(network: Network) -> None:
    down(network, "2026-01-10T10:00Z", "2026-01-10T12:00Z")
    down(network, "2026-01-10T11:00Z", "2026-01-10T13:00Z", state="faulted")
    down(network, "2026-01-10T12:30Z", "2026-01-10T14:00Z", evse=1, connector=1, state="faulted")
    assert measured(network) == (JANUARY - 4 * HOUR, 4 * HOUR, 0)


def test_a_point_is_up_while_one_of_its_connectors_is(network: Network) -> None:
    network.sql(
        "INSERT INTO connectors (organisation_id, station_id, evse, connector, status,"
        " known_since) SELECT organisation_id, station_id, 1, 2, 'available', known_since"
        " FROM connectors"
    )
    down(network, "2026-01-10T10:00Z", "2026-01-10T12:00Z", evse=1, connector=1, state="faulted")
    assert measured(network) == (JANUARY, 0, 0)
    down(
        network, "2026-01-10T11:00Z", "2026-01-10T14:00Z", evse=1, connector=2, state="unavailable"
    )
    assert measured(network) == (JANUARY - HOUR, HOUR, 0)
    # One that came later didn't help before.
    network.sql("UPDATE connectors SET known_since = '2026-01-20Z' WHERE connector = 2")
    assert measured(network)[1] == 2 * HOUR


def test_nothing_is_measured_before_a_point_was_known(network: Network) -> None:
    known(network, "2026-01-31T00:00+01:00")
    down(network, "2026-01-10T10:00Z", "2026-01-10T12:00Z")
    assert measured(network) == (24 * HOUR, 0, 0)
    [point] = get(network, f"/stations/{network.stations['One']}/uptime?month=2026-01")
    assert (point["evse"], point["percent"]) == (1, "100.00")
    assert datetime.fromisoformat(point["since"]) == datetime(2026, 1, 30, 23, tzinfo=UTC)
    found = get(network, "/uptime?month=2025-12")
    assert (found["points"], found["percent"], found["sites"]) == (0, None, [])
    # The future isn't measured either.
    assert get(network, "/uptime?month=2099-01")["points"] == 0


def test_planned_maintenance_is_kept_apart(network: Network) -> None:
    network.station("Two")
    network.sql(
        "INSERT INTO connectors (organisation_id, station_id, evse, connector, status,"
        " known_since) SELECT organisation_id, id, 1, 1, 'available', '2025-12-31T23:00Z'"
        " FROM stations WHERE name = 'Two'"
    )
    for name in ("One", "Two"):
        down(network, "2026-01-10T10:00Z", "2026-01-10T14:00Z", station=name)
    planned(network, "2026-01-10T11:00Z", "2026-01-10T13:00Z", station="One")
    points = get(network, f"/sites/{network.sites['Harbour']}/uptime?month=2026-01")
    assert [
        (p["station"], p["down_seconds"], p["maintenance_seconds"], p["up_seconds"]) for p in points
    ] == [
        ("One", 2 * HOUR, 2 * HOUR, JANUARY - 4 * HOUR),
        ("Two", 4 * HOUR, 0, JANUARY - 4 * HOUR),
    ]
    # For all of the site. What stayed up during it is up.
    planned(network, "2026-01-10T13:00Z", "2026-01-10T20:00Z")
    assert measured(network) == (2 * JANUARY - 8 * HOUR, 4 * HOUR, 4 * HOUR)


def test_a_percentage_is_never_rounded_up(network: Network) -> None:
    down(network, "2026-01-10T10:00:00Z", "2026-01-10T10:00:05Z")
    assert get(network, "/uptime?month=2026-01")["percent"] == "99.99"


def test_the_database_notes_what_connectors_and_stations_say(network: Network) -> None:
    network.connector("One", "occupied", 0)
    assert noted(network) == []
    network.connector("One", "faulted", 0, "GroundFailure")
    # Said again, it is still the same one.
    network.connector("One", "faulted", 0, "GroundFailure")
    assert noted(network) == [(1, 1, "faulted", "GroundFailure", True)]
    network.connector("One", "unavailable", 0)
    network.connector("One", "available", 0)
    network.sql("UPDATE stations SET status = 'faulted', error = 'Door'")
    network.sql("UPDATE stations SET connection_id = NULL")
    network.sql("UPDATE stations SET status = 'available', error = NULL")
    assert noted(network) == [
        (1, 1, "faulted", "GroundFailure", False),
        (1, 1, "unavailable", None, False),
        (0, 0, "faulted", "Door", False),
        (0, 0, "offline", None, True),
    ]
    network.online("One")
    assert [open_ for *_, open_ in noted(network)] == [False] * 4


def offline_minutes(network: Network) -> list[int]:
    with network.owner.connect() as db:
        rows = db.scalars(
            text(
                "SELECT round(extract(epoch FROM coalesce(ended_at, now()) - began_at) / 60)"
                " FROM downtimes WHERE state = 'offline' ORDER BY id"
            )
        )
        return [int(minutes) for minutes in rows]


def last_seen(network: Network, minutes: int) -> None:
    network.sql(
        "UPDATE stations SET last_seen_at = now() - make_interval(mins => :minutes)",
        minutes=minutes,
    )


def test_a_silent_station_is_offline_since_it_last_said_something(network: Network) -> None:
    known(network, "2020-01-01Z")
    # Less than that is normal, also for one that connects again without having let go.
    last_seen(network, 10)
    network.online("One")
    assert noted(network) == []

    last_seen(network, 60)
    station = network.stations["One"]
    month = f"{datetime.now(UTC) - timedelta(minutes=30):%Y-%m}"
    [shown] = get(network, f"/stations/{station}/downtimes?month={month}")
    assert (shown["state"], shown["evse"], shown["ended_at"]) == ("offline", None, None)
    # It speaks again over the same connection.
    network.sql("UPDATE stations SET last_seen_at = now()")
    assert offline_minutes(network) == [60]
    assert noted(network) == [(0, 0, "offline", None, False)]

    last_seen(network, 90)
    network.sql("UPDATE stations SET connection_id = NULL")
    assert offline_minutes(network) == [60, 90]
    network.online("One")
    # A connection that ends is offline from then on.
    last_seen(network, 5)
    network.sql("UPDATE stations SET connection_id = NULL")
    assert offline_minutes(network) == [60, 90, 0]


def test_the_database_has_the_same_idea_of_silence() -> None:
    assert timedelta(minutes=11) == SILENCE


def test_a_real_station_is_followed(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", BOOT_16)
            for status, error in (("Available", "NoError"), ("Faulted", "GroundFailure")):
                said = {"connectorId": 1, "status": status, "errorCode": error}
                await charger.call("StatusNotification", said)
        while (await setup.shown())["online"]:  # noqa: ASYNC110  # nothing tells us when
            await asyncio.sleep(0.05)

    setup.run(scenario)
    month = f"{datetime.now(UTC) + timedelta(hours=1):%Y-%m}"
    path = f"{setup.base}/stations/{setup.station['id']}/downtimes?month={month}"
    found = setup.api.call("GET", path, token=setup.token)[1]
    assert [(one["state"], one["connector"], one["ended_at"]) for one in found] == [
        ("offline", None, None),
        ("faulted", 1, None),
    ]
    assert found[1]["error"]


def test_maintenance_is_planned_ahead(network: Network) -> None:
    path = f"{network.base}/maintenance"
    now = datetime.now(UTC)
    site, station = network.sites["Harbour"], network.stations["One"]

    def plan(status: int, begins: float | None, ends: float, **where: str) -> Any:
        body = {"reason": " New cable ", "ends_at": (now + timedelta(hours=ends)).isoformat()}
        if begins is not None:
            body["begins_at"] = (now + timedelta(hours=begins)).isoformat()
        answer = network.api.call("POST", path, body | where, network.token)
        assert answer[0] == status, answer
        return answer[1]

    assert plan(409, -1, 1, site_id=site)["code"] == "not_planned_ahead"
    assert plan(409, 2, 1, site_id=site)["code"] == "ends_too_early"
    plan(422, 1, 2)
    plan(422, 1, 2, site_id=site, station_id=station)
    later = plan(201, 1, 2, site_id=site)
    assert (later["site"], later["station"], later["reason"]) == ("Harbour", None, "New cable")
    running = plan(201, None, 1, station_id=station)
    assert running["station"] == "One"
    assert [one["id"] for one in get(network, "/maintenance")] == [running["id"], later["id"]]

    # What hasn't begun is gone, what has is over, and stays.
    for one in (later, running):
        assert network.api.call("DELETE", f"{path}/{one['id']}", token=network.token)[0] == 204
    assert get(network, "/maintenance") == []
    begun = datetime.fromisoformat(running["begins_at"]).astimezone() + timedelta(hours=1)
    kept = get(network, f"/maintenance?month={begun:%Y-%m}") or get(
        network, f"/maintenance?month={begun - timedelta(hours=2):%Y-%m}"
    )
    assert [one["id"] for one in kept] == [running["id"]]
    again = network.api.call("DELETE", f"{path}/{running['id']}", token=network.token)
    assert (again[0], again[1]["code"]) == (409, "over")
    assert network.api.call("DELETE", f"{path}/{later['id']}", token=network.token)[0] == 404


def test_the_export_has_the_figures_and_what_they_are_made_of(network: Network) -> None:
    network.sql("UPDATE stations SET name = '=1+1'")
    down(network, "2026-01-10T10:00Z", "2026-01-10T12:00Z")

    def rows(lines: str) -> list[dict[str, str]]:
        path = f"/uptime/export?month=2026-01&lines={lines}"
        return list(csv.DictReader(io.StringIO(get(network, path))))

    assert rows("points") == [
        {
            "site": "Harbour",
            "station": "'=1+1",
            "charging_point": "1",
            "measured_since": "2025-12-31T23:00:00+00:00",
            "up_seconds": str(JANUARY - 2 * HOUR),
            "down_seconds": str(2 * HOUR),
            "maintenance_seconds": "0",
            "percent": "99.73",
        }
    ]
    assert rows("downtimes") == [
        {
            "site": "Harbour",
            "station": "'=1+1",
            "charging_point": "",
            "connector": "",
            "state": "offline",
            "error": "",
            "began_at": "2026-01-10T10:00:00+00:00",
            "ended_at": "2026-01-10T12:00:00+00:00",
        }
    ]
