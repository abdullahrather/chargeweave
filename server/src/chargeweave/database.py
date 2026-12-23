"""The connection to PostgreSQL."""

import asyncio
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import URL, make_url, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

UNREACHABLE = (SQLAlchemyError, TimeoutError)


def psycopg_url(url: str) -> URL:
    return make_url(url).set(drivername="postgresql+psycopg")


def connect(url: str, *, check: bool = True) -> AsyncEngine:
    """Prepares the connection pool. It connects on first use, so the server starts without one.

    With `check`, a connection is tried before it is used again, which costs a round trip each time.
    """
    return create_async_engine(
        psycopg_url(url),
        connect_args={"connect_timeout": 5},
        pool_pre_ping=check,
        # Errors end up in the log; email addresses and hashes must not.
        hide_parameters=True,
    )


async def ping(engine: AsyncEngine) -> None:
    """Raises SQLAlchemyError or TimeoutError unless the database answers within two seconds."""
    async with asyncio.timeout(2), engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


type Sessions = async_sessionmaker[AsyncSession]


def _sessions(request: Request) -> Sessions:
    sessions: Sessions = request.app.state.sessions
    return sessions


# Handlers open their own transactions with `async with sessions.begin()`, so that everything is
# saved before the answer goes out.
Database = Annotated[Sessions, Depends(_sessions)]
