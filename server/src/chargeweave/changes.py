"""Tells open pages which stations have news, so that they needn't ask again and again.

The gateway collects the stations something happened at and announces them once a second. The API
passes that on to everyone who follows the organisation. What happened isn't part of it: a page that
is concerned reads its data again, with the rights the person has.
"""

import asyncio
import contextlib
import json
import logging
from collections import defaultdict
from collections.abc import AsyncIterator, Iterable, Iterator
from itertools import batched
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Sessions
from chargeweave.problems import problems
from chargeweave.tenancy import InOrganisation

log = logging.getLogger(__name__)

CHANNEL = "changes"
# Only what matters for sharing power, for balancing.py: most news are just meter readings.
POWER = "power"
# Sites whose power has to be shared again at once, for balancing.py.
SITES = "sites"
# Sites whose cars have to be planned again at once, for waiting.py.
PLANS = "plans"
EVERY = 1.0
# A notification may have 8,000 bytes, and a station takes 74.
AT_ONCE = 100


async def announce(
    db: AsyncSession, changed: Iterable[tuple[UUID, UUID]], channel: str = CHANNEL
) -> None:
    """Says at which stations of which organisations something changed, with the transaction."""
    for part in batched(changed, AT_ONCE, strict=False):
        names = " ".join(f"{organisation}:{station}" for organisation, station in part)
        await db.execute(select(func.pg_notify(channel, names)))


async def balance_soon(
    db: AsyncSession, organisation_id: UUID, site_id: UUID, *, rewired: bool = False
) -> None:
    """Has the power of the site shared again. `rewired` if other stations hang on it now."""
    names = f"{organisation_id} {site_id}{' rewired' if rewired else ''}"
    await db.execute(select(func.pg_notify(SITES, names)))


async def plan_soon(db: AsyncSession, organisation_id: UUID, site_id: UUID) -> None:
    """Has the cars of the site planned again, with the transaction."""
    await db.execute(select(func.pg_notify(PLANS, f"{organisation_id} {site_id}")))


class Announcer:
    """The gateway's side."""

    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions
        self._changed: set[tuple[UUID, UUID]] = set()
        self._power: set[tuple[UUID, UUID]] = set()

    def changed(self, organisation_id: UUID, station_id: UUID, *, power: bool = False) -> None:
        self._changed.add((organisation_id, station_id))
        if power:
            self._power.add((organisation_id, station_id))

    async def run(self) -> None:
        while True:
            await asyncio.sleep(EVERY)
            if self._changed:
                changed, self._changed = self._changed, set()
                power, self._power = self._power, set()
                try:
                    await self._announce(changed, power)
                except SQLAlchemyError as error:
                    # The pages also look by themselves now and then.
                    log.error("changes were not announced: %r", error)

    async def _announce(
        self, changed: set[tuple[UUID, UUID]], power: set[tuple[UUID, UUID]]
    ) -> None:
        async with self._sessions.begin() as db:
            await announce(db, changed)
            await announce(db, power, POWER)


class Follower:
    """Someone who looks at an organisation's pages."""

    def __init__(self) -> None:
        self._stations: set[str] = set()
        self._news = asyncio.Event()

    def tell(self, station_id: str) -> None:
        self._stations.add(station_id)
        self._news.set()

    async def news(self) -> list[str]:
        """The stations with news since the last time, once there are some."""
        await self._news.wait()
        self._news.clear()
        stations, self._stations = self._stations, set()
        return sorted(stations)


class Changes:
    """The API's side."""

    def __init__(self) -> None:
        self._followers: dict[str, set[Follower]] = defaultdict(set)

    def hear(self, names: str) -> None:
        for name in names.split():
            organisation, _, station = name.partition(":")
            for follower in self._followers.get(organisation, ()):
                follower.tell(station)

    @contextlib.contextmanager
    def follow(self, organisation_id: UUID) -> Iterator[Follower]:
        followers = self._followers[str(organisation_id)]
        follower = Follower()
        followers.add(follower)
        try:
            yield follower
        finally:
            followers.discard(follower)
            if not followers:
                self._followers.pop(str(organisation_id), None)


# Says that the connection still works, also to the proxies in between.
QUIET_SECONDS = 20.0
# Then the browser connects again, and it is checked again who that is.
MOST_SECONDS = 600.0


async def _events(changes: Changes, organisation_id: UUID) -> AsyncIterator[str]:
    ends = asyncio.get_running_loop().time() + MOST_SECONDS
    with changes.follow(organisation_id) as follower:
        yield "retry: 3000\n\n"
        while asyncio.get_running_loop().time() < ends:
            try:
                async with asyncio.timeout(QUIET_SECONDS):
                    stations = await follower.news()
            except TimeoutError:
                yield ": still here\n\n"
            else:
                yield f"data: {json.dumps({'stations': stations})}\n\n"


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Stations"])


@router.get(
    "/changes",
    operation_id="followChanges",
    summary="Which stations have news, as it happens",
    description='Server-sent events such as `{"stations": ["…"]}`, at most one a second. They '
    "don't say what happened. The stream ends after ten minutes, and clients connect again.",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}} | problems(401, 404, 422),
)
async def follow_changes(tenant: InOrganisation, request: Request) -> StreamingResponse:
    async with tenant.as_anyone():
        pass
    return StreamingResponse(
        _events(request.app.state.changes, tenant.id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
