"""Counts tries in the database, so that every server process shares the count."""

import ipaddress
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Request
from sqlalchemy import case, func
from sqlalchemy.dialects.postgresql import insert

from chargeweave.database import Sessions
from chargeweave.models import RateLimit
from chargeweave.problems import too_many_tries
from chargeweave.security import hash_token


@dataclass(frozen=True)
class Limit:
    name: str
    tries: int
    window: timedelta


async def allow(sessions: Sessions, limit: Limit, key: str) -> bool:
    """Counts one try and says whether it is within the limit."""
    row = insert(RateLimit).values(
        key_hash=hash_token(f"{limit.name}:{key}"),
        tries=1,
        window_ends_at=func.now() + limit.window,
    )
    over = RateLimit.window_ends_at <= func.now()
    count = row.on_conflict_do_update(
        index_elements=[RateLimit.key_hash],
        set_={
            "tries": case((over, 1), else_=RateLimit.tries + 1),
            "window_ends_at": case(
                (over, row.excluded.window_ends_at), else_=RateLimit.window_ends_at
            ),
        },
    ).returning(RateLimit.tries)
    async with sessions.begin() as db:
        return (await db.execute(count)).scalar_one() <= limit.tries


async def require(sessions: Sessions, limit: Limit, key: str) -> None:
    """Counts one try and refuses the request when there have been too many."""
    if not await allow(sessions, limit, key):
        raise too_many_tries()


def network(request: Request) -> str:
    """Where a request comes from. One IPv6 customer has a whole /64, so that counts as one."""
    host = request.client.host if request.client else ""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host
    if isinstance(address, ipaddress.IPv6Address):
        return str(address.ipv4_mapped or ipaddress.ip_network((address, 64), strict=False))
    return host
