"""The connection to PostgreSQL."""

import asyncio

from sqlalchemy import make_url, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


def connect(url: str) -> AsyncEngine:
    """Prepares the connection pool. It connects on first use, so the server starts without one."""
    return create_async_engine(make_url(url).set(drivername="postgresql+psycopg"))


async def ping(engine: AsyncEngine) -> None:
    """Raises SQLAlchemyError or TimeoutError unless the database answers within two seconds."""
    async with asyncio.timeout(2), engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


UNREACHABLE = (SQLAlchemyError, TimeoutError)
