"""Cards, and who may charge."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text

from .conftest import Api
from .test_gateway import Charger, Setup, obey, setup, tell

__all__ = ["setup"]


@pytest.fixture
def mira(api: Api) -> str:
    return api.account("mira@example.com")


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira)}"


def test_adding_changing_and_deleting_cards(api: Api, mira: str, base: str) -> None:
    card = api.post(f"{base}/cards", 201, mira, number=" 04a1b2 ", label="Van 1")
    assert (card["number"], card["label"], card["blocked"], card["expires_at"]) == (
        "04A1B2",
        "Van 1",
        False,
        None,
    )
    again = api.post(f"{base}/cards", 409, mira, number="04A1B2", label="Van 2")
    assert again["code"] == "card_known"
    wrong = api.post(f"{base}/cards", 422, mira, number="0 4", label="", expires_at="2027-01-01")
    assert wrong["fields"].keys() == {"number", "label", "expires_at"}
    other = api.post(f"{base}/cards", 201, mira, number="77%_", label="Jonas")

    def found(query: str) -> list[str]:
        status, cards = api.call("GET", f"{base}/cards{query}", token=mira)
        assert status == 200
        return [card["label"] for card in cards]

    assert found("") == ["Jonas", "Van 1"]
    assert (found("?search=van"), found("?search=a1b"), found("?search=7%25_")) == (
        ["Van 1"],
        ["Van 1"],
        ["Jonas"],
    )
    assert found("?search=%25") == ["Jonas"]
    assert (found("?limit=1"), found(f"?before={other['id']}")) == (["Jonas"], ["Van 1"])

    path = f"{base}/cards/{card['id']}"
    change = {"label": "Van one", "blocked": True, "expires_at": "2027-01-01T00:00:00Z"}
    assert api.call("PUT", path, change, mira) == (200, card | change)
    assert api.call("PUT", path, change | {"blocked": False}, mira)[1]["blocked"] is False
    assert api.call("DELETE", path, token=mira)[0] == 204
    assert api.call("DELETE", path, token=mira)[0] == 404
    actions = [entry["action"] for entry in api.call("GET", f"{base}/audit-log", token=mira)[1]]
    assert actions[:6] == [
        "card.deleted",
        "card.unblocked",
        "card.changed",
        "card.blocked",
        "card.added",
        "card.added",
    ]


def test_the_setting_for_unknown_cards(api: Api, mira: str, base: str) -> None:
    organisation = api.call("GET", base, token=mira)[1]
    assert organisation["accept_unknown_cards"] is False
    changed = organisation | {"accept_unknown_cards": True}
    assert api.call("PATCH", base, {"accept_unknown_cards": True}, mira) == (200, changed)
    assert api.call("GET", "/organisations", token=mira)[1] == [changed]
    renamed = api.call("PATCH", base, {"name": "Neu"}, mira)
    assert renamed == (200, changed | {"name": "Neu"})


async def held(setup: Setup, version: str, *numbers: str) -> dict[str, Any]:
    """What the station hears when cards are held to it."""
    verdicts = {}
    async with setup.connect(version) as socket:
        for number in numbers:
            if version == "ocpp1.6":
                answer = await Charger(socket).call("Authorize", {"idTag": number})
                verdicts[number] = answer["idTagInfo"]
            else:
                token = {"idToken": number, "type": "ISO14443"}
                answer = await Charger(socket).call("Authorize", {"idToken": token})
                verdicts[number] = answer["idTokenInfo"]
    return verdicts


@pytest.mark.parametrize(
    ("version", "unknown", "expiry"),
    [
        ("ocpp1.6", "Invalid", "expiryDate"),
        ("ocpp2.0.1", "Unknown", "cacheExpiryDateTime"),
    ],
)
def test_who_may_charge(setup: Setup, version: str, unknown: str, expiry: str) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    late, soon = ((now + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ") for days in (-1, 1))

    def add(**card: Any) -> None:
        setup.api.post(f"{setup.base}/cards", 201, setup.token, label="x", **card)

    add(number="GOOD")
    add(number="SOON", expires_at=soon)
    add(number="LATE", expires_at=late)
    add(number="BLOCKED", blocked=True)
    with setup.owner.begin() as db:
        db.execute(text("UPDATE stations SET cards_version = 5"))  # it has them already

    async def scenario() -> None:
        cards = ("good", "SOON", "LATE", "BLOCKED", "OTHER")
        assert await held(setup, version, *cards) == {
            "good": {"status": "Accepted"},
            "SOON": {"status": "Accepted", expiry: soon},
            "LATE": {"status": "Expired", expiry: late},
            "BLOCKED": {"status": "Blocked"},
            "OTHER": {"status": unknown},
        }
        change = {"accept_unknown_cards": True}
        await asyncio.to_thread(setup.api.call, "PATCH", setup.base, change, setup.token)
        assert {
            number: info["status"]
            for number, info in (await held(setup, version, "OTHER", "BLOCKED")).items()
        } == {"OTHER": "Accepted", "BLOCKED": "Blocked"}

    setup.run(scenario)


def test_a_station_without_card_reader_lets_everyone_charge(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect("ocpp2.0.1") as socket:
            token = {"idToken": "", "type": "NoAuthorization"}
            answer = await Charger(socket).call("Authorize", {"idToken": token})
            assert answer["idTokenInfo"]["status"] == "Accepted"

    setup.run(scenario)


@pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1", "ocpp2.1"])
def test_a_session_shows_who_started_it(setup: Setup, version: str) -> None:
    async def start(charger: Charger, number: str, minute: int) -> str:
        at = f"2026-12-23T10:{minute}:00Z"
        if version == "ocpp1.6":
            answer = await charger.call(
                "StartTransaction",
                {"connectorId": 1, "idTag": number, "meterStart": 0, "timestamp": at},
            )
            return str(answer["idTagInfo"]["status"])
        answer = await charger.call(
            "TransactionEvent",
            {
                "eventType": "Started",
                "timestamp": at,
                "triggerReason": "Authorized",
                "seqNo": 0,
                "transactionInfo": {"transactionId": f"tx-{minute}"},
                "evse": {"id": 1, "connectorId": 1},
                "idToken": {"idToken": number, "type": "Central"},
            },
        )
        return str(answer["idTokenInfo"]["status"])

    async def scenario() -> None:
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            command = await tell(setup, kind="start", evse=1)
            _, asked = await obey(charger, "Accepted")
            pressed = asked["idTag"] if version == "ocpp1.6" else asked["idToken"]["idToken"]
            assert await start(charger, pressed, 10) == "Accepted"
            # Only for a while, and only at this station.
            with setup.owner.begin() as db:
                db.execute(
                    text(
                        "UPDATE station_commands SET created_at = now() - interval '2 hours'"
                        " WHERE id = :id"
                    ),
                    command,
                )
            assert await start(charger, pressed, 11) in {"Invalid", "Unknown"}

            assert await start(charger, "04c3", 20) in {"Invalid", "Unknown"}
            assert await start(charger, "04B2", 30) in {"Invalid", "Unknown"}

    setup.run(scenario)
    # Added afterwards, it is known in the past too.
    setup.api.post(f"{setup.base}/cards", 201, setup.token, number="04B2", label="Van 1")

    def shown(token: str) -> list[tuple[str | None, str | None, str | None]]:
        listed = setup.api.call("GET", f"{setup.base}/charging-sessions", token=token)[1]
        return [(s["card"], s["card_number"], s["person"]) for s in listed]

    owner = [("Van 1", None, None), (None, "04C3", None), (None, None, "Mira")]
    assert shown(setup.token) == [*owner, (None, None, "Mira")]
    viewer = setup.api.join(setup.token, setup.base.split("/")[-1], "viewer@example.com", "viewer")
    assert shown(viewer)[1] == (None, None, None)
