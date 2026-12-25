"""Saves every message the stations send and get, for all of them together.

Each message is saved before it is dealt with or sent. With a transaction for each, saving would be
most of the gateway's work. So while one batch is being saved, the next one gathers.
"""

import asyncio
import contextvars
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

# Enough for a round, and small enough for one statement.
BATCH = 500

SAVE = text("""
    SELECT station_id, connection_id FROM save_station_messages(
        CAST(:organisations AS uuid[]), CAST(:stations AS uuid[]), CAST(:connections AS uuid[]),
        CAST(:from_station AS boolean[]), CAST(:contents AS text[])
    )
""")


@dataclass
class Entry:
    organisation_id: UUID
    station_id: UUID
    connection_id: UUID
    from_station: bool
    # None is a sign of life that isn't worth keeping.
    content: str | None
    # Whether the connection is still the station's.
    saved: asyncio.Future[bool] = field(
        default_factory=lambda: asyncio.get_running_loop().create_future()
    )


class Journal:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._waiting: list[Entry] = []
        self._saving: asyncio.Task[None] | None = None

    async def save(self, entry: Entry) -> bool:
        """Returns once the entry is saved: whether the connection is still the station's."""
        self._waiting.append(entry)
        if self._saving is None:
            # It saves for all, so it doesn't belong to the message that happened to be first.
            self._saving = asyncio.create_task(self._save_all(), context=contextvars.Context())
        return await entry.saved

    async def _save_all(self) -> None:
        try:
            while self._waiting:
                batch, self._waiting = self._waiting[:BATCH], self._waiting[BATCH:]
                try:
                    current = await self._save(batch)
                except Exception as error:
                    for entry in batch:
                        if not entry.saved.done():
                            entry.saved.set_exception(error)
                    continue
                for entry in batch:
                    # Whoever waited may have been cancelled.
                    if not entry.saved.done():
                        entry.saved.set_result((entry.station_id, entry.connection_id) in current)
        finally:
            self._saving = None

    async def _save(self, batch: list[Entry]) -> set[tuple[UUID, UUID]]:
        async with self._engine.begin() as db:
            rows = await db.execute(
                SAVE,
                {
                    "organisations": [entry.organisation_id for entry in batch],
                    "stations": [entry.station_id for entry in batch],
                    "connections": [entry.connection_id for entry in batch],
                    "from_station": [entry.from_station for entry in batch],
                    # PostgreSQL can't store this character, and no valid message has it.
                    "contents": [
                        entry.content and entry.content.replace("\x00", "\ufffd") for entry in batch
                    ],
                },
            )
            return {(row.station_id, row.connection_id) for row in rows}
