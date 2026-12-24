"""Keeping a charging point for a card. How commands get to a station is in test_gateway.py."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text

from .test_gateway import Charger, Setup, obey, outcome, setup

__all__ = ["setup"]

UNTIL = (datetime.now(UTC) + timedelta(hours=2)).replace(microsecond=0)
IN_WIRE = UNTIL.strftime("%Y-%m-%dT%H:%M:%SZ")
VERSIONS = pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1"])


async def call(setup: Setup, method: str, path: str, body: Any = None) -> tuple[int, Any]:
    return await asyncio.to_thread(setup.api.call, method, setup.base + path, body, setup.token)


async def card(setup: Setup, **change: Any) -> str:
    """The id of the card, after it was changed."""
    [found] = (await call(setup, "GET", "/cards"))[1]
    if change:
        body = {"label": found["label"], **change}
        assert (await call(setup, "PUT", f"/cards/{found['id']}", body))[0] == 200
    return str(found["id"])


async def reserve(
    setup: Setup, want: int = 202, until: datetime = UNTIL, card_id: str | None = None
) -> dict[str, Any]:
    body = {"evse": 1, "card_id": card_id or await card(setup), "until": until.isoformat()}
    path = f"/stations/{setup.station['id']}/reservations"
    status, answer = await call(setup, "POST", path, body)
    assert status == want, answer
    return dict(answer)


async def kept(setup: Setup, query: str = "") -> list[dict[str, Any]]:
    status, found = await call(setup, "GET", f"/reservations{query}")
    assert status == 200
    return list(found)


@VERSIONS
def test_a_charging_point_is_kept_until_it_is_cancelled(setup: Setup, version: str) -> None:
    async def scenario() -> None:
        van = (await call(setup, "POST", "/vehicles", {"name": "Van 1"}))[1]["id"]
        await card(setup, vehicle_id=van)
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            given = await reserve(setup)
            assert "04A1" not in str(given), "not everyone may see the number"
            assert [one["state"] for one in await kept(setup)] == ["waiting"]
            action, asked = await obey(charger, "Accepted")
            assert action == "ReserveNow"
            number = asked.pop("reservationId" if version == "ocpp1.6" else "id")
            assert (
                asked
                == {
                    "ocpp1.6": {"connectorId": 1, "expiryDate": IN_WIRE, "idTag": "04A1"},
                    "ocpp2.0.1": {
                        "evseId": 1,
                        "expiryDateTime": IN_WIRE,
                        "idToken": {"idToken": "04A1", "type": "ISO14443"},
                    },
                }[version]
            )
            assert await outcome(setup, given) == ("accepted", "Accepted")

            [one] = await kept(setup, f"?station_id={setup.station['id']}")
            assert (one["id"], one["state"], one["evse"]) == (given["id"], "active", 1)
            assert (one["card"], one["vehicle"], one["station"]) == ("Van 1", "Van 1", "One")
            assert datetime.fromisoformat(one["until"]) == UNTIL
            assert await kept(setup, f"?vehicle_id={van}") == [one]
            organisation = setup.base.split("/")[-1]
            tilda = await asyncio.to_thread(
                setup.api.join, setup.token, organisation, "tilda@example.com", "technician"
            )
            [seen] = await kept(replace(setup, token=tilda))
            assert seen == one | {"card": None, "vehicle_id": None, "vehicle": None}
            assert await kept(setup, f"?site_id={setup.station['site_id']}") == [one]
            assert await kept(setup, f"?site_id={van}") == []
            assert await kept(setup, f"?vehicle_id={given['id']}") == []

            status, cancelled = await call(setup, "POST", f"/reservations/{one['id']}/cancel")
            assert status == 202
            # It has forgotten it, so it keeps nothing.
            asked_for = await obey(charger, "Rejected")
            assert asked_for == ("CancelReservation", {"reservationId": number})
            assert (await outcome(setup, cancelled))[0] == "accepted"
            assert await kept(setup) == []

    setup.run(scenario)


@VERSIONS
def test_it_ends_when_its_card_charges(setup: Setup, version: str) -> None:
    async def scenario() -> None:
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            given = await reserve(setup)
            _, asked = await obey(charger, "Accepted")
            await outcome(setup, given)
            number = asked["reservationId" if version == "ocpp1.6" else "id"]
            for reservation in (number + 1, number):
                at = datetime.now(UTC).isoformat()
                assert len(await kept(setup)) == 1
                if version == "ocpp1.6":
                    start = {"connectorId": 1, "idTag": "04A1", "meterStart": 0, "timestamp": at}
                    more = {"reservationId": reservation}
                    await charger.call("StartTransaction", start | more)
                else:
                    event = {
                        "eventType": "Started",
                        "timestamp": at,
                        "triggerReason": "Authorized",
                        "seqNo": 0,
                        "transactionInfo": {"transactionId": f"tx-{reservation}"},
                        "evse": {"id": 1, "connectorId": 1},
                        "reservationId": reservation,
                    }
                    await charger.call("TransactionEvent", event)
            assert await kept(setup) == []

    setup.run(scenario)


def test_a_station_may_drop_it(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect("ocpp2.0.1") as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            given = await reserve(setup)
            _, asked = await obey(charger, "Accepted")
            await outcome(setup, given)
            dropped = {"reservationId": asked["id"], "reservationUpdateStatus": "Removed"}
            assert await charger.call("ReservationStatusUpdate", dropped) == {}
            assert await kept(setup) == []

    setup.run(scenario)


def test_what_a_station_refuses_is_not_kept(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            given = await reserve(setup)
            await obey(charger, "Occupied")
            assert await outcome(setup, given) == ("rejected", "Occupied")
            assert await kept(setup) == []
            # Without an answer nobody knows.
            given = await reserve(setup)
            await socket.recv()
        assert await outcome(setup, given) == ("unanswered", None)
        assert [one["state"] for one in await kept(setup)] == ["unsure"]
        with setup.owner.begin() as db:
            db.execute(text("UPDATE reservations SET until = now()"))
        assert await kept(setup) == []

    setup.run(scenario)


def test_what_can_not_be_reserved(setup: Setup) -> None:
    async def scenario() -> None:
        assert (await reserve(setup, 409))["code"] == "station_offline"
        now = datetime.now(UTC)
        for until in (now - timedelta(minutes=1), now + timedelta(days=8)):
            await reserve(setup, 422, until)
        await reserve(setup, 404, card_id=setup.station["id"])
        await card(setup, blocked=True)
        assert (await reserve(setup, 409))["code"] == "card_refused"
        await card(setup, expires_at=(now - timedelta(days=1)).isoformat())
        assert (await reserve(setup, 409))["code"] == "card_refused"

        new = {"number": "0123456789ABCDEF012345", "label": "Long"}
        long = (await call(setup, "POST", "/cards", new))[1]["id"]
        async with setup.connect() as socket:
            await Charger(socket).call("Heartbeat", {})
            assert (await reserve(setup, 409, card_id=long))["code"] == "card_too_long"

    setup.run(scenario)


def test_a_deleted_card_leaves_the_reservation(setup: Setup) -> None:
    """The station still turns others away, so somebody has to be able to cancel it."""

    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            await reserve(setup)
            await obey(charger, "Accepted")
            assert (await call(setup, "DELETE", f"/cards/{await card(setup)}"))[0] == 204
            [one] = await kept(setup)
            assert (one["card"], one["vehicle"]) == (None, None)

    setup.run(scenario)
