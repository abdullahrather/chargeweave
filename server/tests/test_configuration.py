"""What the settings of stations should be, and what they say they are."""

import asyncio
import json
from collections.abc import Callable
from typing import Any

import pytest

from chargeweave.configuration import same

from .test_bulk import Fleet, fleet
from .test_gateway import BOOT_16, BOOT_201, Charger, Setup, setup

__all__ = ["fleet", "setup"]

DUO = {"vendor": "Voltwerk", "model": "Duo 22"}


@pytest.mark.parametrize(
    ("one", "other", "want"),
    [
        ("60", "60", True),
        ("60", "60.0", True),
        ("60", "61", False),
        ("True", "true", True),
        ("true", "false", False),
        ("a,b", "b, a", True),
        ("a,a,b", "a,b,b", False),
        ("Kiel", "kiel", False),
        ("NaN", "nan", False),
        ("", "0", False),
    ],
)
def test_values_that_mean_the_same(one: str, other: str, want: bool) -> None:
    assert same(one, other) is want
    assert same(other, one) is want


class Station:
    """A station with settings that answers what the gateway asks."""

    def __init__(self, version: str, settings: dict[str, str]) -> None:
        self.version = version
        self.settings = settings
        self.changed: list[tuple[str, str]] = []
        self.answer = "Accepted"
        self.works = True
        self.reads = 0

    async def listen(self, charger: Charger, until: Callable[[], bool]) -> None:
        while not until():
            _, unique_id, action, payload = json.loads(
                await asyncio.wait_for(charger.socket.recv(), 5)
            )
            answer = getattr(self, action)(payload)
            await charger.socket.send(json.dumps([3, unique_id, answer]))

    async def boot(self, charger: Charger) -> None:
        boot = BOOT_16 if self.version == "ocpp1.6" else BOOT_201
        await charger.call("BootNotification", boot)

    def _change(self, name: str, value: str) -> str:
        self.changed.append((name, value))
        if self.works:
            self.settings[name] = value
        return self.answer

    def GetConfiguration(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.reads += 1
        known = {name.lower(): (name, value) for name, value in self.settings.items()}
        found = [known[key.lower()] for key in payload["key"] if key.lower() in known]
        return {
            "configurationKey": [
                {"key": name, "readonly": False, "value": value} for name, value in found
            ],
            "unknownKey": [key for key in payload["key"] if key.lower() not in known],
        }

    def ChangeConfiguration(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {"status": self._change(payload["key"], payload["value"])}

    def GetVariables(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.reads += 1
        results = []
        for asked in payload["getVariableData"]:
            value = self.settings.get(f"{asked['component']['name']}.{asked['variable']['name']}")
            results.append(
                asked | {"attributeStatus": "UnknownVariable"}
                if value is None
                else asked | {"attributeStatus": "Accepted", "attributeValue": value}
            )
        return {"getVariableResult": results}

    def SetVariables(self, payload: dict[str, Any]) -> dict[str, Any]:
        [asked] = payload["setVariableData"]
        name = f"{asked['component']['name']}.{asked['variable']['name']}"
        status = self._change(name, asked.pop("attributeValue"))
        return {"setVariableResult": [asked | {"attributeStatus": status}]}


async def call(setup: Setup, method: str, path: str, body: Any = None, want: int = 200) -> Any:
    status, answer = await asyncio.to_thread(
        setup.api.call, method, setup.base + path, body, setup.token
    )
    assert status == want, answer
    return answer


async def shown(setup: Setup, until: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:
    """The station's settings by name, once they are so."""
    async with asyncio.timeout(5):
        while True:
            found = await call(setup, "GET", f"/stations/{setup.station['id']}/settings")
            settings = {one["name"]: one for one in found}
            if until(settings):
                return settings
            await asyncio.sleep(0.02)


NAMES = {
    "ocpp1.6": ("HeartbeatInterval", "MeterValueSampleInterval", "Missing"),
    "ocpp2.0.1": ("OCPPCommCtrlr.HeartbeatInterval", "SampledDataCtrlr.TxUpdatedInterval", "A.b"),
}
NAMES["ocpp2.1"] = NAMES["ocpp2.0.1"]


@pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1", "ocpp2.1"])
def test_a_difference_is_shown_and_set_back_on_request(setup: Setup, version: str) -> None:
    beat, sample, missing = NAMES[version]
    station = Station(version, {beat: "300", sample: "900"})
    wanted = [
        {"name": beat, "value": "300"},
        {"name": sample, "value": "60"},
        {"name": missing, "value": "1"},
    ]

    async def scenario() -> None:
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await station.boot(charger)
            told = await call(setup, "PUT", "/station-settings", DUO | {"settings": wanted})
            assert [one["not_read"] for one in told["settings"]] == [1, 1, 1]
            await station.listen(charger, lambda: station.reads == 1)
            now = await shown(setup, lambda all: all[beat]["read_at"])
            assert {
                name: (one["said"], one["known"], one["same"]) for name, one in now.items()
            } == {
                beat: ("300", True, True),
                sample: ("900", True, False),
                missing: (None, False, None),
            }
            assert station.changed == [], "nothing is changed by itself"

            asked = await call(setup, "POST", "/station-settings/set-back", DUO, 202)
            assert asked == {"settings": 1}
            await station.listen(charger, lambda: station.reads == 2)
            now = await shown(setup, lambda all: all[sample]["same"])
            assert station.changed == [(sample, "60")]
            assert (now[sample]["asked_at"], now[sample]["answer"]) == (None, None)
            again = await call(setup, "POST", "/station-settings/set-back", DUO, 409)
            assert again["code"] == "nothing_to_set_back"

    setup.run(scenario)


def test_what_a_station_answers_is_shown(setup: Setup) -> None:
    station = Station("ocpp1.6", {"HeartbeatInterval": "900"})
    station.answer, station.works = "Rejected", False

    async def scenario() -> None:
        settings = [{"name": "HeartbeatInterval", "value": "300"}]
        async with setup.connect() as socket:
            charger = Charger(socket)
            await station.boot(charger)
            await call(setup, "PUT", "/station-settings", DUO | {"settings": settings})
            await station.listen(charger, lambda: station.reads == 1)
            await shown(setup, lambda all: all["HeartbeatInterval"]["read_at"])
            await call(setup, "POST", "/station-settings/set-back", DUO, 202)
            await station.listen(charger, lambda: station.reads == 2)
            now = await shown(setup, lambda all: all["HeartbeatInterval"]["answer"])
            assert now["HeartbeatInterval"]["answer"] == "Rejected"
            assert now["HeartbeatInterval"]["same"] is False

            # It says the new value at once, but it doesn't count before a restart.
            station.answer, station.works = "RebootRequired", True
            await call(setup, "POST", "/station-settings/set-back", DUO, 202)
            await station.listen(charger, lambda: station.reads == 3)
            now = await shown(setup, lambda all: all["HeartbeatInterval"]["same"])
            assert now["HeartbeatInterval"]["answer"] == "RebootRequired"
        async with setup.connect() as socket:
            charger = Charger(socket)
            await station.boot(charger)
            await station.listen(charger, lambda: station.reads == 4)
            now = await shown(setup, lambda all: all["HeartbeatInterval"]["answer"] is None)
            assert now["HeartbeatInterval"]["same"] is True

    setup.run(scenario)


def test_a_station_that_was_away_gets_it_when_it_is_back(setup: Setup) -> None:
    station = Station("ocpp1.6", {"HeartbeatInterval": "900"})

    async def scenario() -> None:
        settings = [{"name": "HeartbeatInterval", "value": "300"}]
        async with setup.connect() as socket:
            charger = Charger(socket)
            await station.boot(charger)
            await call(setup, "PUT", "/station-settings", DUO | {"settings": settings})
            await station.listen(charger, lambda: station.reads == 1)
            await shown(setup, lambda all: all["HeartbeatInterval"]["read_at"])
        while (await setup.shown())["online"]:  # noqa: ASYNC110  # nothing tells us when
            await asyncio.sleep(0.02)
        await call(setup, "POST", "/station-settings/set-back", DUO, 202)
        async with setup.connect() as socket:
            charger = Charger(socket)
            await station.boot(charger)
            await station.listen(charger, lambda: station.reads == 2)
            await shown(setup, lambda all: all["HeartbeatInterval"]["same"])
            assert station.changed == [("HeartbeatInterval", "300")]

    setup.run(scenario)


def look(fleet: Fleet, method: str, path: str, body: Any = None, want: int = 200) -> Any:
    status, answer = fleet.api.call(method, fleet.base + path, body, fleet.token)
    assert status == want, answer
    return answer


def test_many_stations_are_counted_and_listed(fleet: Fleet) -> None:
    fleet.sql("UPDATE stations SET vendor = 'Voltwerk', model = 'Duo 22', ocpp_version = '1.6'")
    settings = [{"name": "b", "value": "60"}, {"name": "A", "value": "true"}]
    look(fleet, "PUT", "/station-settings", DUO | {"settings": settings})
    fleet.sql(
        "INSERT INTO station_settings (organisation_id, station_id, name, known, value, read_at)"
        " SELECT organisation_id, id, 'b', name <> 'S01',"
        " CASE WHEN name = 'S01' THEN NULL WHEN name < 'S05' THEN '900' ELSE '60.0' END, now()"
        " FROM stations WHERE name < 'S20'"
    )
    [model] = look(fleet, "GET", "/station-settings")
    assert (model["stations"], model["ocpp_versions"]) == (25, ["1.6"])
    first, second = model["settings"]
    assert (first["name"], first["not_read"]) == ("A", 25)
    assert second == {
        "name": "b",
        "value": "60",
        "as_wanted": 15,
        "different": 4,
        "unknown": 1,
        "not_read": 5,
        "others": [{"value": "900", "stations": 4}],
    }
    path = "/station-settings/stations?vendor=Voltwerk&model=Duo%2022"
    found = look(fleet, "GET", path)
    assert [one["name"] for one in found] == ["S00", "S02", "S03", "S04"]
    assert [(one["name"], one["said"]) for one in found[0]["different"]] == [("b", "900")]

    # One station first, to see whether it works there.
    one = DUO | {"station_id": found[0]["station_id"], "name": "b"}
    assert look(fleet, "POST", "/station-settings/set-back", one, 202) == {"settings": 1}
    assert [bool(one["different"][0]["asked_at"]) for one in look(fleet, "GET", path)] == [
        True,
        False,
        False,
        False,
    ]
    assert look(fleet, "POST", "/station-settings/set-back", DUO, 202) == {"settings": 4}

    # With another value, nobody has asked for it yet, and one that isn't wanted is forgotten.
    look(fleet, "PUT", "/station-settings", DUO | {"settings": [{"name": "b", "value": "30"}]})
    now = look(fleet, "GET", path)
    assert len(now) == 19
    assert not any(one["different"][0]["asked_at"] for one in now)
    look(fleet, "PUT", "/station-settings", DUO | {"settings": []})
    assert look(fleet, "GET", path) == []


@pytest.mark.parametrize(
    "settings",
    [
        [{"name": "AuthorizationKey", "value": "x"}],
        [{"name": "SecurityCtrlr.BasicAuthPassword", "value": "x"}],
        [{"name": "LocalAuthListEnabled", "value": "false"}],
        [{"name": "a", "value": "1"}, {"name": "A", "value": "2"}],
        [{"name": "two words", "value": "1"}],
    ],
)
def test_some_settings_are_refused(fleet: Fleet, settings: list[dict[str, str]]) -> None:
    fleet.sql("UPDATE stations SET vendor = 'Voltwerk', model = 'Duo 22'")
    look(fleet, "PUT", "/station-settings", DUO | {"settings": settings}, 422)


def test_a_model_that_nobody_has(fleet: Fleet) -> None:
    look(fleet, "PUT", "/station-settings", DUO | {"settings": []}, 409)
