"""Alarms are raised, emailed and closed by themselves."""

import asyncio
import contextlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text

from chargeweave import alarms
from chargeweave.alarms import Watch
from chargeweave.mail import Mail

from .conftest import Api
from .test_gateway import Charger, Setup, setup

__all__ = ["setup"]


@dataclass
class Network:
    """An organisation whose stations are set to a state in the database."""

    api: Api
    owner: Engine
    token: str
    base: str
    stations: dict[str, str] = field(default_factory=dict)
    sites: dict[str, str] = field(default_factory=dict)

    def station(self, name: str, site: str = "Harbour", identity: str = "") -> None:
        if site not in self.sites:
            made = self.api.post(f"{self.base}/sites", 201, self.token, name=site, address="Kiel")
            self.sites[site] = made["id"]
        path = f"{self.base}/sites/{self.sites[site]}/stations"
        body = {"name": name, "identity": identity or name}
        self.stations[name] = self.api.post(path, 201, self.token, **body)["id"]
        self.online(name)

    def sql(self, statement: str, **values: Any) -> None:
        with self.owner.begin() as db:
            db.execute(text(statement), values)

    def online(self, name: str) -> None:
        self.sql(
            "UPDATE stations SET last_seen_at = now(), connection_id = uuidv7() WHERE id = :id",
            id=self.stations[name],
        )

    def offline(self, name: str, minutes: int) -> None:
        self.sql(
            "UPDATE stations SET connection_id = NULL,"
            " last_seen_at = now() - make_interval(mins => :minutes) WHERE id = :id",
            id=self.stations[name],
            minutes=minutes,
        )

    def connector(self, name: str, status: str, minutes: int, error: str | None = None) -> None:
        self.sql(
            "INSERT INTO connectors"
            " (organisation_id, station_id, evse, connector, status, error, updated_at)"
            " SELECT organisation_id, id, 1, 1, :status, :error,"
            " now() - make_interval(mins => :minutes) FROM stations WHERE id = :id"
            " ON CONFLICT (station_id, evse, connector) DO UPDATE"
            " SET status = excluded.status, error = excluded.error,"
            " updated_at = excluded.updated_at",
            id=self.stations[name],
            status=status,
            error=error,
            minutes=minutes,
        )

    def rules(self, **changes: int | None) -> None:
        rules = {
            "offline_minutes": 10,
            "fault_minutes": 2,
            "unused_days": None,
            "at_risk_minutes": 120,
            "email_minutes": 1,
        }
        answer = self.api.call("PUT", f"{self.base}/alarm-settings", rules | changes, self.token)
        assert answer[0] == 204

    def look(self, mailer: Any = None) -> None:
        self.api.in_server(
            lambda sessions: Watch(sessions, mailer or self.api.outbox, "http://web.test/").look()
        )

    def time_passes(self, minutes: int) -> None:
        self.sql(
            "UPDATE alarms SET raised_at = raised_at - make_interval(mins => :minutes)",
            minutes=minutes,
        )

    def alarms(self, query: str = "?open=true") -> list[Any]:
        found: list[Any] = self.api.call("GET", f"{self.base}/alarms{query}", token=self.token)[1]
        return found

    def open(self) -> list[tuple[str, str, str | None]]:
        self.look()
        return sorted((a["kind"], a["site"], a["station"]) for a in self.alarms())

    def mails(self) -> list[Mail]:
        return [mail for mail in self.api.outbox.sent if "/alarms" in mail.body]


@pytest.fixture
def network(api: Api, owner: Engine) -> Network:
    token = api.account("mira@example.com")
    return Network(api, owner, token, f"/organisations/{api.organisation(token)}")


def test_a_station_that_stays_away_is_an_alarm_until_it_is_back(network: Network) -> None:
    for name in ("One", "Two"):
        network.station(name)
    network.offline("One", 9)
    assert network.open() == []
    network.offline("One", 11)
    assert network.open() == [("offline", "Harbour", "One")]
    [alarm] = network.alarms()
    assert network.open() == [("offline", "Harbour", "One")]
    assert network.alarms() == [alarm]  # the same one, not another

    network.online("One")
    assert network.open() == []
    [closed] = network.alarms("?open=false")
    assert closed["closed_at"]
    assert closed["id"] == alarm["id"]
    network.offline("One", 11)
    assert network.open() == [("offline", "Harbour", "One")]
    assert len(network.alarms("")) == 2


def test_a_silent_gateway_is_noticed(network: Network) -> None:
    network.station("One")
    network.sql("UPDATE stations SET last_seen_at = now() - interval '2 hours'")
    assert network.open() == [("offline", "Harbour", "One")]


def test_a_station_that_never_connected_is_no_alarm(network: Network) -> None:
    network.station("One")
    network.sql("UPDATE stations SET connection_id = NULL, last_seen_at = NULL")
    assert network.open() == []


def test_a_whole_site_is_one_alarm(network: Network) -> None:
    for name in ("One", "Two", "Three"):
        network.station(name)
    network.station("Four", site="Depot")
    network.offline("One", 20)
    assert network.open() == [("offline", "Harbour", "One")]
    # The others follow: one alarm for all, although they aren't away for long yet.
    network.offline("Two", 3)
    network.offline("Three", 1)
    assert network.open() == [("offline", "Harbour", None)]
    network.online("Two")
    assert network.open() == [("offline", "Harbour", "One")]


def test_a_fault_says_what_the_station_calls_it(network: Network) -> None:
    network.station("One")
    network.connector("One", "faulted", minutes=1, error="GroundFailure")
    assert network.open() == []
    network.connector("One", "faulted", minutes=3, error="GroundFailure")
    assert network.open() == [("fault", "Harbour", "One")]
    assert network.alarms()[0]["detail"] == "GroundFailure"
    network.sql("UPDATE stations SET status = 'faulted', status_since = now(), error = 'Door'")
    network.look()
    [alarm] = network.alarms()
    assert alarm["detail"] == "Door, GroundFailure"
    # Nobody knows whether it still is faulty while it is away.
    network.offline("One", 60)
    assert network.open() == [("fault", "Harbour", "One"), ("offline", "Harbour", "One")]
    network.online("One")
    network.sql("UPDATE stations SET status = 'available', error = NULL")
    network.connector("One", "available", minutes=0)
    assert network.open() == []


def test_a_station_that_nobody_uses(network: Network) -> None:
    network.station("One")
    network.sql("UPDATE stations SET created_at = now() - interval '30 days'")
    assert network.open() == []
    network.rules(unused_days=7)
    assert network.open() == [("unused", "Harbour", "One")]
    network.sql(
        "INSERT INTO charging_sessions"
        " (organisation_id, station_id, transaction_id, started_at, ended_at)"
        " SELECT organisation_id, id, '1', now() - interval '9 days', now() - interval '8 days'"
        " FROM stations"
    )
    assert network.open() == [("unused", "Harbour", "One")]
    network.sql("UPDATE charging_sessions SET ended_at = NULL")  # and goes on
    assert network.open() == []


def test_what_is_turned_off_closes_too(network: Network) -> None:
    network.station("One")
    network.offline("One", 11)
    network.connector("One", "faulted", minutes=3)
    assert len(network.open()) == 2
    network.rules(offline_minutes=None, fault_minutes=None)
    assert network.open() == []


def test_alarms_nobody_takes_are_emailed_once_and_together(network: Network) -> None:
    network.rules(email_minutes=15)
    names = [f"S{n:02}" for n in range(23)]
    for name in [*names, "Online"]:
        network.station(name)
    organisation = network.base.split("/")[-1]
    network.api.join(network.token, organisation, "jonas@example.com", "operator")
    network.api.join(network.token, organisation, "lena@example.com", "viewer")
    quiet = network.api.join(network.token, organisation, "nora@example.com", "operator")
    path = f"{network.base}/alarm-emails"
    assert network.api.call("PUT", path, {"email_me": False}, quiet)[0] == 204
    assert network.api.call("GET", f"{network.base}/alarm-settings", token=quiet)[1] == {
        "offline_minutes": 10,
        "fault_minutes": 2,
        "unused_days": None,
        "at_risk_minutes": 120,
        "email_minutes": 15,
        "email_me": False,
    }

    for name in names:
        network.offline(name, 11)
    network.look()
    network.look()
    assert network.mails() == []
    network.time_passes(15)
    [taken] = [alarm for alarm in network.alarms() if alarm["station"] == "S00"]
    assert (
        network.api.call("POST", f"{network.base}/alarms/{taken['id']}/take", token=quiet)[0] == 204
    )
    network.look()
    network.look()
    mails = network.mails()
    assert sorted(mail.to for mail in mails) == ["jonas@example.com", "mira@example.com"]
    assert mails[0].subject == "Nordlicht Laden: 22 alarms"
    assert "S01: not connected" in mails[0].body
    assert "S00" not in mails[0].body
    assert "… and 2 more" in mails[0].body
    assert f"http://web.test/en/organisations/{organisation}/alarms" in mails[0].body


def test_one_alarm(network: Network) -> None:
    network.station("One")
    network.offline("One", 11)
    network.look()
    [alarm] = network.alarms()
    assert network.api.call("GET", f"{network.base}/alarms/{alarm['id']}", token=network.token) == (
        200,
        alarm,
    )
    assert (
        network.api.call("GET", f"{network.base}/alarms/{uuid4()}", token=network.token)[0] == 404
    )


def test_an_email_that_fails_is_tried_again(network: Network) -> None:
    class Broken:
        async def send(self, _: Mail) -> None:
            raise OSError("no mail server")

    network.rules(email_minutes=1)
    for name in ("One", "Two"):
        network.station(name)
    network.offline("One", 11)
    network.look()
    network.time_passes(1)
    network.look(Broken())
    assert network.mails() == []
    network.look()
    [mail] = network.mails()
    assert mail.subject == "Nordlicht Laden: One: not connected"


@pytest.mark.parametrize("error", [RuntimeError("deleted just now"), TimeoutError()])
def test_trouble_with_one_organisation_loses_no_email_of_another(
    network: Network, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    network.rules(email_minutes=1)
    for name in ("One", "Two"):
        network.station(name)
    network.offline("One", 11)
    network.look()
    network.time_passes(1)
    look_at = Watch._look_at
    seen: list[Any] = []

    async def trouble_after_the_first(self: Watch, organisation_id: Any) -> Any:
        seen.append(organisation_id)
        if str(organisation_id) not in network.base:
            raise error
        return await look_at(self, organisation_id)

    monkeypatch.setattr(Watch, "_look_at", trouble_after_the_first)
    own = network.base.split("/")[-1]

    async def look(sessions: Any) -> None:
        watch = Watch(sessions, network.api.outbox, "http://web.test/")
        monkeypatch.setattr(alarms, "_organisations", lambda _: _both(own))
        await watch.look()

    network.api.in_server(look)
    assert len(seen) == 2
    assert len(network.mails()) == 1


async def _both(own: str) -> list[UUID]:
    return [UUID(own), uuid4()]


def test_looking_goes_on_after_any_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(alarms, "EVERY", 0.0)
    looks = 0

    async def look(_: Watch) -> None:
        nonlocal looks
        looks += 1
        raise RuntimeError("something nobody thought of")

    monkeypatch.setattr(Watch, "look", look)

    async def scenario() -> None:
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(0.05):
                await Watch(None, None, "").run()  # type: ignore[arg-type]

    asyncio.run(scenario())
    assert looks > 1


def test_no_emails_when_turned_off(network: Network) -> None:
    network.rules(email_minutes=None)
    network.station("One")
    network.offline("One", 11)
    network.look()
    network.time_passes(100_000)
    network.look()
    assert network.mails() == []


def test_the_first_to_take_an_alarm_has_it(network: Network) -> None:
    network.station("One")
    network.offline("One", 11)
    network.look()
    [alarm] = network.alarms()
    assert (alarm["taken_at"], alarm["taken_by"]) == (None, None)
    count = f"{network.base}/alarms/count"
    assert network.api.call("GET", count, token=network.token)[1] == {"open": 1, "waiting": 1}

    other = network.api.join(
        network.token, network.base.split("/")[-1], "jonas@example.com", "operator"
    )
    take = f"{network.base}/alarms/{alarm['id']}/take"
    assert network.api.call("POST", take, token=network.token)[0] == 204
    first = network.alarms()
    assert first[0]["taken_by"] == "Mira"
    assert network.api.call("POST", take, token=other)[0] == 204
    assert network.alarms() == first
    assert network.api.call("GET", count, token=network.token)[1] == {"open": 1, "waiting": 0}


def test_rules_have_to_make_sense(network: Network) -> None:
    path = f"{network.base}/alarm-settings"
    rules = {
        "offline_minutes": -1,
        "fault_minutes": 2,
        "unused_days": 366,
        "at_risk_minutes": 0,
        "email_minutes": None,
    }
    status, answer = network.api.call("PUT", path, rules, network.token)
    assert (status, set(answer["fields"])) == (422, {"offline_minutes", "unused_days"})
    network.rules(offline_minutes=5)
    network.rules(offline_minutes=5)  # changes nothing, so it isn't written down again
    log = network.api.call("GET", f"{network.base}/audit-log", token=network.token)[1]
    assert [entry["action"] for entry in log].count("alarms.changed") == 1


def test_alarms_come_in_pages(network: Network) -> None:
    for name in ("One", "Two", "Three", "Online"):
        network.station(name)
    for name in ("One", "Two", "Three"):
        network.offline(name, 11)
    network.look()
    every = network.alarms("")
    assert len(every) == 3
    assert network.alarms("?limit=2") == every[:2]
    assert network.alarms(f"?limit=2&before={every[1]['id']}") == every[2:]


def test_a_fault_is_as_old_as_when_it_was_first_reported(setup: Setup, owner: Engine) -> None:
    def ages() -> list[Any]:
        with owner.begin() as db:
            return list(
                db.execute(
                    text(
                        "SELECT status_since, updated_at FROM stations"
                        " JOIN connectors ON station_id = stations.id"
                    )
                ).one()
            )

    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            say: Callable[..., dict[str, Any]] = lambda connector, status: {  # noqa: E731
                "connectorId": connector,
                "errorCode": "OtherError",
                "status": status,
            }
            for connector in (0, 1):
                await charger.call("StatusNotification", say(connector, "Faulted"))
            before = ages()
            for connector in (0, 1):
                await charger.call("StatusNotification", say(connector, "Faulted"))
            assert ages() == before
            for connector in (0, 1):
                await charger.call("StatusNotification", say(connector, "Available"))
            after = ages()
            assert all(a > b for a, b in zip(after, before, strict=True))

    setup.run(scenario)
