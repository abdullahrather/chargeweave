"""Asks stations for the settings that somebody looks after, and changes them back on request.

What the settings should be is in configuration.py.
"""

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import datetime

from ocpp.exceptions import OCPPError
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from websockets import ConnectionClosed

from chargeweave.configuration import same
from chargeweave.database import Sessions
from chargeweave.gateway.link import Link
from chargeweave.models import ModelSetting, Station, StationSetting
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

EVERY = 6 * 60 * 60.0
# A change concerns all stations of a model. They are asked a few at a time.
AT_ONCE = 20
# How many seconds a station waits at most while the gateway is crowded.
LONGEST_WAIT = 60

RESTART = "RebootRequired"


class SettingsKeeper:
    def __init__(self, sessions: Sessions, crowded: Callable[[], bool]) -> None:
        self._sessions = sessions
        self._crowded = crowded
        self._turns = asyncio.Semaphore(AT_ONCE)

    @staticmethod
    def is_time(link: Link) -> bool:
        return time.monotonic() - link.settings_asked_at > EVERY

    async def look(self, link: Link, *, restarted: bool = False) -> bool:
        """Changes what is to be set back, then asks how the settings are. Returns whether there
        was anything to ask. If it fails, the next look tries again."""
        link.settings_asked_at = time.monotonic()
        async with link.reading_settings, self._turns:
            for _ in range(LONGEST_WAIT):
                if not self._crowded():
                    break
                await asyncio.sleep(1)
            try:
                return await self._look(link, restarted)
            except (OCPPError, TimeoutError, ConnectionClosed) as error:
                log.info("station %s did not tell its settings: %r", link.station.id, error)
                return True

    async def _look(self, link: Link, restarted: bool) -> bool:
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            wanted = await _wanted(db, link)
            if not wanted:
                return False
            asked = await _asked(db, link)
        for name, (_, answer) in asked.items():
            if answer is None and name in wanted:
                await self._set_back(link, name, wanted[name], asked[name][0])

        said = await link.read_settings(list(wanted))
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            await self._save(db, link, wanted, said, restarted=restarted)
        return True

    async def _set_back(self, link: Link, name: str, value: str, asked_at: datetime) -> None:
        try:
            answer = await link.change_setting(name, value)
        except OCPPError as error:
            answer = error.code
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            await db.execute(
                update(StationSetting)
                .where(
                    StationSetting.station_id == link.station.id,
                    StationSetting.name == name,
                    # Somebody may have wanted something else in the meantime.
                    StationSetting.asked_at == asked_at,
                )
                .values(answer=answer)
            )

    async def _save(
        self,
        db: AsyncSession,
        link: Link,
        wanted: dict[str, str],
        said: dict[str, str | None],
        *,
        restarted: bool,
    ) -> None:
        station = link.station
        # Nothing is written for a station that was deleted, or for what nobody wants any more.
        if await _wanted(db, link, lock=True) != wanted:
            return
        of_station = StationSetting.station_id == station.id
        await db.execute(
            delete(StationSetting).where(of_station, StationSetting.name.not_in(wanted))
        )
        new = insert(StationSetting).values(
            [
                {
                    "station_id": station.id,
                    "organisation_id": station.organisation_id,
                    "name": name,
                    "known": name in said,
                    "value": said.get(name),
                    "read_at": func.now(),
                }
                for name in wanted
            ]
        )
        await db.execute(
            new.on_conflict_do_update(
                index_elements=[StationSetting.station_id, StationSetting.name],
                set_={name: new.excluded[name] for name in ("known", "value", "read_at")},
            )
        )
        works = [name for name, value in said.items() if value and same(value, wanted[name])]
        done = update(StationSetting).where(
            of_station, StationSetting.name.in_(works), StationSetting.answer.is_not(None)
        )
        if not restarted:
            # Some say the new value at once, although it only counts after a restart.
            done = done.where(StationSetting.answer != RESTART)
        await db.execute(done.values(asked_at=None, answer=None))


async def _wanted(db: AsyncSession, link: Link, *, lock: bool = False) -> dict[str, str]:
    """What the settings of the station should be, by name."""
    query = (
        select(ModelSetting.name, ModelSetting.value)
        .join(
            Station,
            (Station.organisation_id == ModelSetting.organisation_id)
            & (Station.vendor == ModelSetting.vendor)
            & (Station.model == ModelSetting.model),
        )
        .where(Station.id == link.station.id)
    )
    if lock:
        # Against being changed or deleted, not against the station's next message.
        query = query.with_for_update(read=True, key_share=True)
    return {name: value for name, value in await db.execute(query)}


async def _asked(db: AsyncSession, link: Link) -> dict[str, tuple[datetime, str | None]]:
    rows = await db.execute(
        select(StationSetting.name, StationSetting.asked_at, StationSetting.answer).where(
            StationSetting.station_id == link.station.id, StationSetting.asked_at.is_not(None)
        )
    )
    return {name: (asked_at, answer) for name, asked_at, answer in rows if asked_at}
