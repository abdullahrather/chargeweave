"""Works out a station's charging sessions again from its saved messages.

    python -m chargeweave.rebuild <organisation id> <station identity> [--apply]

It shows what would be different, and changes it only with --apply. Useful after a mistake in how
messages were understood was fixed. Messages are kept for 30 days, so older sessions stay as they
are. The gateway can keep running.
"""

import argparse
import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID, uuid7

from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from websockets.asyncio.server import ServerConnection

from chargeweave.database import connect
from chargeweave.gateway.journal import Journal
from chargeweave.gateway.station import ConnectedStation
from chargeweave.gateway.v16 import Link16
from chargeweave.gateway.v21 import Link21
from chargeweave.models import ChargingSession, MeterReading, Station, StationMessage

# Whose a session is, and what was said about it. No report of a session has that.
KEPT = {
    "id",
    "organisation_id",
    "station_id",
    "transaction_id",
    "vehicle_id",
    "partner_permission_id",
    "leaves_at",
    "wanted_kwh",
    "price_version_id",
    "cost_due",
    # The car says it in a message of its own.
    "can_return_w",
}
COLUMNS = [column.name for column in ChargingSession.__table__.columns if column.name not in KEPT]


@dataclass(frozen=True)
class Difference:
    transaction_id: str
    # The name of the value, and what it was and will be.
    changes: dict[str, tuple[Any, Any]]


class _Rebuilt(ConnectedStation):
    """Takes the reports of old messages, all in one transaction."""

    def __init__(self, engine: AsyncEngine, db: AsyncSession, station: Station) -> None:
        super().__init__(
            async_sessionmaker(engine), Journal(engine), None, station.organisation_id, station.id
        )
        self._db = db

    @contextlib.asynccontextmanager
    async def _begin(self) -> AsyncIterator[AsyncSession]:
        # A message that can't be dealt with doesn't spoil the others.
        async with self._db.begin_nested():
            yield self._db

    async def _save(self, message: str | None, *, from_station: bool) -> None:
        """They are saved already."""


class _Nobody:
    async def send(self, answer: str) -> None:
        """The station got its answer back then."""


async def rebuild(
    engine: AsyncEngine, organisation_id: UUID, identity: str, *, apply: bool
) -> list[Difference]:
    async with AsyncSession(engine) as db, db.begin() as transaction:
        original = await db.scalar(
            select(Station).where(
                Station.organisation_id == organisation_id, Station.identity == identity
            )
        )
        if original is None:
            raise SystemExit("There is no such station.")
        # Nobody waits to hear about sessions of long ago.
        await db.execute(text("SET LOCAL chargeweave.no_webhooks = 'yes'"))
        # Before reading the messages: what the gateway learns from now on comes on top.
        await db.execute(
            select(ChargingSession.id)
            .where(ChargingSession.station_id == original.id)
            .order_by(ChargingSession.id)
            .with_for_update()
        )
        # The messages go to a copy of the station, and then the sessions of both are compared.
        copy = Station(
            organisation_id=organisation_id,
            site_id=original.site_id,
            name=original.name,
            identity=f"rebuild {uuid7()}",
            password_hash=b"",
        )
        db.add(copy)
        await db.flush()
        await _replay(engine, db, original, copy)
        differences = await _compare(db, original.id, copy.id)
        if not apply:
            await transaction.rollback()
            return differences
        await _take_over(db, original.id, copy.id, [found.transaction_id for found in differences])
        await db.delete(copy)
        return differences


async def _replay(engine: AsyncEngine, db: AsyncSession, original: Station, copy: Station) -> None:
    messages = (
        await db.execute(
            select(StationMessage.from_station, StationMessage.content)
            .where(
                StationMessage.organisation_id == original.organisation_id,
                StationMessage.station_id == original.id,
            )
            .order_by(StationMessage.id)
        )
    ).all()
    station = _Rebuilt(engine, db, copy)
    nobody = cast("ServerConnection", _Nobody())
    # 2.1 takes what 2.0.1 does and more. The station may have changed over in the meantime.
    v16, v21 = Link16(station, nobody), Link21(station, nobody)
    numbers = _numbers_given([(row.from_station, row.content) for row in messages])
    for place, (from_station, content) in enumerate(messages):
        match _parsed(content) if from_station else None:
            case [2, _, "TransactionEvent", *_]:
                link: Link16 | Link21 = v21
            case [2, _, "StartTransaction", *_] if place in numbers:
                station.next_number, link = numbers[place], v16
            case [2, _, "StopTransaction", *_] | [2, _, "MeterValues", {"connectorId": _}]:
                link = v16
            case _:
                continue
        await link.route_message(content)


def _numbers_given(messages: list[tuple[bool, str]]) -> dict[int, int]:
    """Which number each StartTransaction got, by its place among the messages."""
    numbers: dict[int, int] = {}
    asked: dict[str, int] = {}
    for place, (from_station, content) in enumerate(messages):
        match from_station, _parsed(content):
            case True, [2, str(unique_id), "StartTransaction", *_]:
                asked[unique_id] = place
            case False, [3, str(unique_id), {"transactionId": int(number)}] if unique_id in asked:
                numbers[asked.pop(unique_id)] = number
    return numbers


def _parsed(content: str) -> Any:
    try:
        return json.loads(content)
    except ValueError, RecursionError:
        return None


async def _compare(db: AsyncSession, original: UUID, copy: UUID) -> list[Difference]:
    before, after = await _sessions(db, original), await _sessions(db, copy)
    differences = []
    for transaction_id, new in after.items():
        # Without its start, the messages before it are gone already.
        old = before.get(transaction_id, dict.fromkeys(new))
        if old["start_reported"] and not new["start_reported"]:
            continue
        changes = {name: (old[name], new[name]) for name in new if old[name] != new[name]}
        if changes:
            differences.append(Difference(transaction_id, changes))
    return differences


async def _sessions(db: AsyncSession, station_id: UUID) -> dict[str, dict[str, Any]]:
    table = ChargingSession.__table__
    rows = await db.execute(
        select(table).where(table.c.station_id == station_id).order_by(table.c.id)
    )
    sessions = {row.id: row for row in rows}
    readings: dict[UUID, list[tuple[Any, ...]]] = {id_: [] for id_ in sessions}
    for reading in await db.execute(
        select(
            MeterReading.session_id,
            MeterReading.at,
            MeterReading.energy_wh,
            MeterReading.power_w,
            MeterReading.returned_wh,
            MeterReading.returned_w,
            MeterReading.soc,
        )
        .join(ChargingSession, ChargingSession.id == MeterReading.session_id)
        .where(ChargingSession.station_id == station_id)
        .order_by(MeterReading.at)
    ):
        readings[reading.session_id].append(tuple(reading[1:]))
    return {
        row.transaction_id: {
            **{name: getattr(row, name) for name in COLUMNS},
            "readings": readings[id_],
        }
        for id_, row in sessions.items()
    }


async def _take_over(db: AsyncSession, original: UUID, copy: UUID, changed: list[str]) -> None:
    values = {"original": original, "copy": copy, "changed": changed}
    names = ", ".join(COLUMNS)
    for statement in (
        # The session keeps its id, whatever else changes.
        f"""
        INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, {names})
        SELECT organisation_id, :original, transaction_id, {names} FROM charging_sessions
        WHERE station_id = :copy AND transaction_id = ANY(:changed)
        ORDER BY id
        ON CONFLICT (station_id, transaction_id) DO UPDATE
        SET ({names}) = ROW({", ".join(f"excluded.{name}" for name in COLUMNS)})
        """,  # noqa: S608  # the names are those of our own table
        """
        UPDATE charging_sessions SET cost_due = true
        WHERE station_id = :original AND transaction_id = ANY(:changed)
        """,
        """
        DELETE FROM meter_readings USING charging_sessions AS old
        WHERE session_id = old.id AND station_id = :original AND transaction_id = ANY(:changed)
        """,
        """
        INSERT INTO meter_readings (
            organisation_id, session_id, at, energy_wh, power_w, returned_wh, returned_w, soc
        )
        SELECT
            reading.organisation_id, old.id, at, reading.energy_wh, reading.power_w,
            reading.returned_wh, reading.returned_w, reading.soc
        FROM charging_sessions AS old
        JOIN charging_sessions AS new USING (transaction_id)
        JOIN meter_readings AS reading ON reading.session_id = new.id
        WHERE old.station_id = :original AND new.station_id = :copy
            AND transaction_id = ANY(:changed)
        """,
    ):
        await db.execute(text(statement), values)


class RebuildSettings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    # The server's own role can't delete readings.
    migration_database_url: PostgresDsn


async def _main() -> None:
    parser = argparse.ArgumentParser(prog="python -m chargeweave.rebuild")
    parser.add_argument("organisation", type=UUID, help="the organisation's id")
    parser.add_argument("station", help="the station's identity")
    parser.add_argument("--apply", action="store_true", help="change what is different")
    asked = parser.parse_args()
    settings = RebuildSettings()  # type: ignore[call-arg]  # filled from the environment
    engine = connect(str(settings.migration_database_url))
    try:
        found = await rebuild(engine, asked.organisation, asked.station, apply=asked.apply)
    finally:
        await engine.dispose()
    for difference in found:
        print(f"Session {difference.transaction_id}")
        for name, (old, new) in difference.changes.items():
            if name == "readings":
                old, new = f"{len(old or [])} readings", f"{len(new)} readings"
            print(f"  {name}: {old} -> {new}")
    done = "changed" if asked.apply else "different (nothing was changed)"
    print(f"{len(found)} sessions {done}.")


if __name__ == "__main__":
    asyncio.run(_main())
