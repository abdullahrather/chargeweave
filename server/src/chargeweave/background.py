"""Work that goes on after the answer: emails, and clearing out what has expired."""

import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError

from chargeweave.database import Sessions
from chargeweave.models import EmailToken, PasskeyChallenge, RateLimit, Session

log = logging.getLogger(__name__)


class Background:
    def __init__(self) -> None:
        self._tasks: set[asyncio.Task[None]] = set()

    def run(self, name: str, work: Coroutine[Any, Any, None]) -> None:
        """Starts the work and returns at once. A failure is logged."""
        task = asyncio.create_task(self._logged(name, work))
        self._tasks.add(task)  # asyncio itself only keeps a weak reference
        task.add_done_callback(self._tasks.discard)

    async def finish(self) -> None:
        """Waits for everything that was started."""
        while self._tasks:
            await asyncio.wait(self._tasks)

    @staticmethod
    async def _logged(name: str, work: Coroutine[Any, Any, None]) -> None:
        try:
            await work
        except Exception:
            log.exception("%s failed", name)


async def empty_deleted(sessions: Sessions) -> None:
    """Deletes what organisations have left behind that were deleted, all but their books."""
    async with sessions.begin() as db:
        await db.execute(select(func.empty_deleted_organisations()))


async def clean_up(sessions: Sessions) -> None:
    """Deletes what has expired, and what is too old. docs/personal-data.md has the periods."""
    async with sessions.begin() as db:
        await db.execute(delete(Session).where(Session.expires_at <= func.now()))
        await db.execute(delete(EmailToken).where(EmailToken.expires_at <= func.now()))
        await db.execute(delete(PasskeyChallenge).where(PasskeyChallenge.expires_at <= func.now()))
        await db.execute(delete(RateLimit).where(RateLimit.window_ends_at <= func.now()))
        await db.execute(select(func.delete_expired_invitations()))
        await db.execute(select(func.delete_expired_sso_sign_ins()))
        await db.execute(select(func.delete_old_station_messages()))
        await db.execute(select(func.delete_old_webhook_deliveries()))
        await db.execute(select(func.delete_old_conversations()))
        await db.execute(select(func.forget_people()))
    await empty_deleted(sessions)


async def clean_up_hourly(sessions: Sessions) -> None:
    while True:
        try:
            await clean_up(sessions)
        except SQLAlchemyError as error:
            log.error("clean-up failed, trying again in an hour: %r", error)
        await asyncio.sleep(3600)
