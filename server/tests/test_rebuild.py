"""Sessions worked out again from the messages the stations sent."""

import asyncio
import json
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import Engine, text

from chargeweave.database import connect
from chargeweave.rebuild import Difference, rebuild

from .test_gateway import Charger, Setup, setup

__all__ = ["setup"]


def run(setup: Setup, *, apply: bool = False) -> list[Difference]:
    async def main() -> list[Difference]:
        engine = connect(setup.owner.url.render_as_string(hide_password=False))
        try:
            organisation = UUID(setup.base.split("/")[-1])
            return await rebuild(engine, organisation, "CW-1", apply=apply)
        finally:
            await engine.dispose()

    return asyncio.run(main())


def stored(owner: Engine) -> list[Any]:
    """Everything about the sessions and their readings."""
    with owner.begin() as db:
        # The server does it too, but nobody knows when.
        db.execute(text("UPDATE charging_sessions SET cost_due = false"))
        return [
            list(db.execute(text(query)))
            for query in (
                "SELECT * FROM charging_sessions ORDER BY id",
                "SELECT * FROM meter_readings ORDER BY session_id, at",
                "SELECT identity FROM stations",
            )
        ]


async def charge_16(setup: Setup) -> None:
    """Two sessions. The first one's end comes after the second one has started."""
    async with setup.connect() as socket:
        charger = Charger(socket)

        async def start(minute: int, wh: int) -> int:
            answer = await charger.call(
                "StartTransaction",
                {
                    "connectorId": 1,
                    "idTag": "04A1",
                    "meterStart": wh,
                    "timestamp": f"2026-12-23T10:{minute}:00Z",
                },
            )
            return int(answer["transactionId"])

        async def stop(number: int, minute: int, wh: int) -> None:
            await charger.call(
                "StopTransaction",
                {
                    "transactionId": number,
                    "meterStop": wh,
                    "timestamp": f"2026-12-23T10:{minute}:00Z",
                },
            )

        first = await start(10, 100)
        assert await start(10, 100) == first
        # One message nobody can deal with.
        await charger.say([2, "bad", "StopTransaction", {"transactionId": first}])
        second = await start(30, 900)
        await stop(first, 20, 900)
        value = {"timestamp": "2026-12-23T10:35:00Z", "sampledValue": [{"value": "1000"}]}
        await charger.call(
            "MeterValues", {"connectorId": 1, "transactionId": second, "meterValue": [value]}
        )
        await stop(second, 40, 1500)


async def charge_2(setup: Setup, version: str = "ocpp2.0.1", **more: str) -> None:
    async with setup.connect(version) as socket:
        for sequence, kind in enumerate(("Started", "Updated", "Ended")):
            at = f"2026-12-23T11:0{sequence}:00Z"
            await Charger(socket).call(
                "TransactionEvent",
                {
                    "eventType": kind,
                    "timestamp": at,
                    "triggerReason": "MeterValuePeriodic",
                    "seqNo": sequence,
                    "transactionInfo": {"transactionId": f"tx-{version}", **more},
                    "evse": {"id": 1, "connectorId": 1},
                    "meterValue": [{"timestamp": at, "sampledValue": [{"value": sequence * 500}]}],
                },
            )


@pytest.fixture
def charged(setup: Setup) -> Setup:
    async def scenario() -> None:
        await charge_16(setup)
        await charge_2(setup)
        # 2.0.1 has no such thing.
        await charge_2(setup, "ocpp2.1", operationMode="ChargingOnly")

    setup.run(scenario)
    return setup


def test_nothing_differs_when_nothing_is_wrong(charged: Setup) -> None:
    before = stored(charged.owner)
    assert len(before[0]) == 4
    assert run(charged) == []
    assert run(charged, apply=True) == []
    assert stored(charged.owner) == before


def test_wrong_and_missing_sessions_are_put_right(charged: Setup) -> None:
    with charged.owner.begin() as db:
        # What the driver wants is in no message, so it stays.
        wish = "leaves_at = '2026-12-23T17:00:00Z', wanted_kwh = 20"
        db.execute(text(f"UPDATE charging_sessions SET {wish} WHERE number = 1"))
    before = stored(charged.owner)
    with charged.owner.begin() as db:
        db.execute(
            text(
                "INSERT INTO webhooks (organisation_id, url, secret, events) SELECT id, 'x', '',"
                " '{session.started,session.ended}' FROM organisations"
            )
        )
        db.execute(text("UPDATE charging_sessions SET end_wh = 1, meter_wh = 1 WHERE number = 1"))
        db.execute(text("DELETE FROM meter_readings WHERE energy_wh = 1000"))
        db.execute(text("UPDATE meter_readings SET energy_wh = 7 WHERE energy_wh = 500"))
        db.execute(text("DELETE FROM charging_sessions WHERE number = 2"))
    wrong = stored(charged.owner)

    found = {difference.transaction_id: difference.changes for difference in run(charged)}
    assert found.keys() == {"1", "2", "tx-ocpp2.0.1", "tx-ocpp2.1"}
    assert {name: str(new) for name, (_, new) in found["1"].items()} == {
        "end_wh": "900.000",
        "meter_wh": "900.000",
    }
    assert stored(charged.owner) == wrong, "only looking changes nothing"

    run(charged, apply=True)
    assert run(charged) == []
    with charged.owner.connect() as db:
        told = db.scalar(text("SELECT count(*) FROM webhook_deliveries"))
    assert told == 0, "nobody is told about sessions of long ago"

    def without_ids(state: list[Any]) -> list[Any]:
        sessions, readings, stations = state
        columns = [row._asdict() for row in sessions]
        return [
            sorted(json.dumps(row | {"id": ""}, default=str) for row in columns),
            sorted(row[2:] for row in readings),
            stations,
        ]

    after = stored(charged.owner)
    assert without_ids(after) == without_ids(before)
    # Those that were there keep their ids.
    assert {row.id for row in wrong[0]} < {row.id for row in after[0]}


def test_sessions_older_than_the_messages_stay(charged: Setup) -> None:
    before = stored(charged.owner)
    with charged.owner.begin() as db:
        db.execute(
            text(
                "DELETE FROM station_messages WHERE content LIKE '%\"Started\"%'"
                " OR content LIKE '%StartTransaction%'"
            )
        )
    assert run(charged, apply=True) == []
    assert stored(charged.owner) == before
