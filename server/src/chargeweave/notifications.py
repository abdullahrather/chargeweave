"""Hearing from the other processes, through PostgreSQL's LISTEN and NOTIFY."""

import asyncio
import logging
from collections.abc import Callable, Mapping

import psycopg

log = logging.getLogger(__name__)


async def listen(
    database_url: str, channels: Mapping[str, Callable[[str], None]], ready: asyncio.Event
) -> None:
    """Hands over what is said on the channels until it is cancelled. Comes back when the database
    does; what was said meanwhile is lost."""
    while True:
        try:
            async with await psycopg.AsyncConnection.connect(
                database_url, autocommit=True, connect_timeout=5, keepalives_idle=30
            ) as connection:
                for channel in channels:
                    await connection.execute(f"LISTEN {channel}")
                ready.set()
                async for notification in connection.notifies():
                    channels[notification.channel](notification.payload)
        except psycopg.OperationalError as error:
            log.error("can't hear the other processes, trying again: %r", error)
        await asyncio.sleep(1)
