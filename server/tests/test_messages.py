"""Looking up what a station and the gateway said."""

import json
from typing import Any

from .conftest import Api
from .test_gateway import BOOT_16, Charger, Setup, setup

__all__ = ["setup"]


def listed(setup: Setup, query: str = "") -> list[dict[str, Any]]:
    path = f"{setup.base}/stations/{setup.station['id']}/messages?{query}"
    status, answer = setup.api.call("GET", path, token=setup.token)
    assert status == 200, answer
    return list(answer)


def actions(messages: list[dict[str, Any]]) -> list[str | None]:
    return [message["action"] for message in messages]


def test_messages_come_with_their_answers(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", BOOT_16)
            assert (await charger.say([2, "m-2", "Nonsense", {}]))[0] == 4
            await socket.send("not json")
            await charger.call("Authorize", {"idTag": "04A1"})

    setup.run(scenario)
    messages = [message for message in listed(setup) if message["from_station"]]
    assert actions(messages) == ["Authorize", None, "Nonsense", "BootNotification"]
    authorize, unreadable, unknown, boot = messages
    assert json.loads(authorize["content"])[3] == {"idTag": "04A1"}
    assert json.loads(authorize["answer"]["content"])[2]["idTagInfo"]["status"] == "Accepted"
    assert authorize["answer"]["error"] is False
    assert (unreadable["content"], unreadable["answer"]) == ("not json", None)
    assert unknown["answer"]["error"] is True
    # The same id was used again later. Each has its own answer.
    assert "currentTime" in boot["answer"]["content"]

    assert actions(listed(setup, "action=authorize")) == ["Authorize"]
    assert all(not message["from_station"] for message in listed(setup, "from_station=false"))
    everything = listed(setup)
    first = listed(setup, "limit=2")
    assert first + listed(setup, f"before={first[-1]['id']}") == everything


def test_what_was_said_about_a_session(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", BOOT_16)
            for connector in (1, 2):
                start = {
                    "connectorId": connector,
                    "idTag": "04A1",
                    "meterStart": 0,
                    "timestamp": "2026-12-23T10:00:00Z",
                }
                number = (await charger.call("StartTransaction", start))["transactionId"]
                stop = {
                    "transactionId": number,
                    "meterStop": 100,
                    "timestamp": "2026-12-23T10:30:00Z",
                }
                await charger.call("StopTransaction", stop)

    setup.run(scenario)
    path = f"{setup.base}/charging-sessions"
    second, _ = setup.api.call("GET", path, token=setup.token)[1]
    messages = listed(setup, f"session_id={second['id']}")
    assert actions(messages) == ["StopTransaction", "StartTransaction"]
    assert json.loads(messages[1]["content"])[3]["connectorId"] == 2


def test_technicians_see_no_card_numbers(setup: Setup) -> None:
    listed_cards = [{"idTag": "04A1B2", "idTagInfo": {"status": "Accepted", "parentIdTag": "P-7"}}]
    said = [
        [2, "a", "Authorize", {"idTag": "04A1B2"}],
        [2, "b", "Authorize", {"idToken": {"idToken": "04A1B2", "type": "ISO14443"}}],
        [2, "c", "SendLocalList", {"localAuthorizationList": listed_cards}],
        [2, "d", "DataTransfer", {"vendorId": "x", "data": json.dumps({"idTag": "04A1B2"})}],
        # Too long, which the answer says with the number in it.
        [2, "e", "Authorize", {"idTag": "04A1B2" * 5}],
    ]

    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", BOOT_16)
            for message in said:
                await charger.say(message)
            await socket.send('[2, "f", "Authorize", {"idTag": "04A1B2')

    setup.run(scenario)
    assert str(listed(setup)).count("04A1B2") > len(said)
    organisation = setup.base.split("/")[-1]
    setup.token = setup.api.join(setup.token, organisation, "tilda@example.com", "technician")
    seen = listed(setup)
    assert "04A1B2" not in str(seen)
    assert "P-7" not in str(seen)
    first = next(one for one in seen if one["content"].startswith('[2, "a"'))
    assert json.loads(first["content"]) == [2, "a", "Authorize", {"idTag": "***"}]


def test_only_those_who_run_the_network_read_messages(setup: Setup, api: Api) -> None:
    path = f"{setup.base}/stations/{setup.station['id']}/messages"
    unknown = "session_id=00000000-0000-7000-8000-000000000000"
    assert api.call("GET", f"{path}?{unknown}", token=setup.token)[0] == 404
