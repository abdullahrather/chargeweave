"""Partners fetch our locations and tariffs."""

from collections import defaultdict
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AwareDatetime, NaiveDatetime, TypeAdapter
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, aliased

from chargeweave.database import Sessions
from chargeweave.models import Organisation, RoamingObject
from chargeweave.roaming.handshake import VERSION
from chargeweave.roaming.ocpi import Asking, OcpiError, Route, answer, who
from chargeweave.roaming.shared import refresh
from chargeweave.roaming.shown import moment
from chargeweave.tenancy import enter

MOST = 100

type Json = dict[str, Any]

router = APIRouter(prefix="/ocpi", route_class=Route, include_in_schema=False)

_MOMENT: TypeAdapter[datetime] = TypeAdapter(AwareDatetime | NaiveDatetime)


async def connected(request: Request) -> Asking:
    """The token of an invitation is only good for getting to know each other."""
    asking = await who(request)
    if asking.state != "connected":
        raise OcpiError(401, 2000, "Register first.")
    return asking


Partner = Annotated[Asking, Depends(connected)]


@asynccontextmanager
async def _shown_to(request: Request, asking: Asking) -> AsyncIterator[tuple[AsyncSession, Json]]:
    """What there is right now, and whose it is."""
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        await refresh(db, asking.organisation_id)
        organisation = await db.get_one(Organisation, asking.organisation_id)
        yield (
            db,
            {"country_code": organisation.roaming_country, "party_id": organisation.roaming_party},
        )


@dataclass(frozen=True)
class Page:
    offset: int
    limit: int
    since: datetime | None
    until: datetime | None

    @property
    def changes(self) -> bool:
        """Only what changed is asked for, so also what is gone since."""
        return self.since is not None


def _page(request: Request) -> Page:
    asked = request.query_params
    try:
        offset, limit = int(asked.get("offset", 0)), int(asked.get("limit", MOST))
        since, until = (
            _moment(asked[name]) if name in asked else None for name in ("date_from", "date_to")
        )
    except ValueError:  # Pydantic's too
        raise OcpiError(400, 2001, "Not a number or not a time.") from None
    if not (0 <= offset < 2**63 and limit > 0):
        raise OcpiError(400, 2001, "offset or limit is too small or too big.")
    return Page(offset, min(limit, MOST), since, until)


def _moment(said: str) -> datetime:
    at = _MOMENT.validate_python(said)
    # Without a time zone it is UTC in OCPI.
    return at if at.tzinfo else at.replace(tzinfo=UTC)


async def _find(
    db: AsyncSession,
    asking: Asking,
    kind: str,
    updated_at: ColumnElement[datetime] | InstrumentedAttribute[datetime],
    page: Page,
    *,
    gone_too: bool = True,
) -> tuple[list[tuple[RoamingObject, datetime]], int]:
    query = select(RoamingObject, updated_at).where(
        RoamingObject.organisation_id == asking.organisation_id, RoamingObject.kind == kind
    )
    if not (gone_too and page.changes):
        query = query.where(~RoamingObject.removed)
    if page.since:
        query = query.where(updated_at >= page.since)
    if page.until:
        query = query.where(updated_at < page.until)
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    # The oldest first, so that new ones don't move the others to another page.
    query = query.order_by(RoamingObject.created_at, RoamingObject.id)
    found = await db.execute(query.offset(page.offset).limit(page.limit))
    return [(one, at) for one, at in found], total or 0


def _answer_page(
    request: Request, asking: Asking, objects: list[Json], total: int, page: Page
) -> Response:
    headers = {"X-Total-Count": str(total), "X-Limit": str(MOST)}
    after = page.offset + page.limit
    if after < total:
        asked = {**request.query_params, "offset": after, "limit": page.limit}
        path = request.url.path.removeprefix(router.prefix)
        headers["Link"] = f'<{asking.roaming.url}{path}?{urlencode(asked)}>; rel="next"'
    return answer(objects, headers=headers)


@router.get(f"/{VERSION}/locations")
async def list_locations(request: Request, asking: Partner) -> Response:
    page = _page(request)
    async with _shown_to(request, asking) as (db, ours):
        point = aliased(RoamingObject)
        # A location is as new as the newest of its charging points.
        updated_at = func.greatest(
            RoamingObject.updated_at,
            select(func.max(point.updated_at))
            .where(
                point.organisation_id == RoamingObject.organisation_id,
                point.location_id == RoamingObject.id,
            )
            .scalar_subquery(),
        )
        found, total = await _find(db, asking, "location", updated_at, page)
        locations = await _locations(db, found, ours, gone_too=page.changes)
    return _answer_page(request, asking, locations, total, page)


@router.get(f"/{VERSION}/tariffs")
async def list_tariffs(request: Request, asking: Partner) -> Response:
    page = _page(request)
    async with _shown_to(request, asking) as (db, ours):
        # There is no way to say in a list that one is gone, so it just isn't there.
        found, total = await _find(
            db, asking, "tariff", RoamingObject.updated_at, page, gone_too=False
        )
        tariffs = [
            {**ours, "id": str(one.id), **one.body, "last_updated": moment(at)} for one, at in found
        ]
    return _answer_page(request, asking, tariffs, total, page)


@router.get(f"/{VERSION}/locations/{{location_id}}")
async def get_location(request: Request, asking: Partner, location_id: str) -> Response:
    return answer(await _one_location(request, asking, location_id))


@router.get(f"/{VERSION}/locations/{{location_id}}/{{evse_uid}}")
async def get_evse(request: Request, asking: Partner, location_id: str, evse_uid: str) -> Response:
    return answer(_in(await _one_location(request, asking, location_id), "evses", "uid", evse_uid))


@router.get(f"/{VERSION}/locations/{{location_id}}/{{evse_uid}}/{{connector_id}}")
async def get_connector(
    request: Request, asking: Partner, location_id: str, evse_uid: str, connector_id: str
) -> Response:
    location = await _one_location(request, asking, location_id)
    evse = _in(location, "evses", "uid", evse_uid)
    return answer(_in(evse, "connectors", "id", connector_id))


UNKNOWN_OBJECT = OcpiError(404, 2003, "There is no such object.")


def _in(whole: Json, parts: str, name: str, wanted: str) -> Json:
    for part in whole.get(parts, []):
        if part[name] == wanted.lower():
            found: Json = part
            return found
    raise UNKNOWN_OBJECT


async def _one_location(request: Request, asking: Asking, location_id: str) -> Json:
    try:
        wanted = UUID(location_id)
    except ValueError:
        raise UNKNOWN_OBJECT from None
    async with _shown_to(request, asking) as (db, ours):
        found = await db.get(RoamingObject, (asking.organisation_id, "location", wanted))
        if found is None:
            raise UNKNOWN_OBJECT
        [location] = await _locations(db, [(found, found.updated_at)], ours, gone_too=True)
    return location


async def _locations(
    db: AsyncSession,
    found: Sequence[tuple[RoamingObject, datetime]],
    ours: Json,
    *,
    gone_too: bool,
) -> list[Json]:
    """Whole ones, with their charging points and connectors."""
    points: dict[UUID | None, list[RoamingObject]] = defaultdict(list)
    query = (
        select(RoamingObject)
        .where(RoamingObject.location_id.in_([one.id for one, _ in found]))
        .order_by(RoamingObject.created_at, RoamingObject.id)
    )
    for point in await db.scalars(query):
        points[point.location_id].append(point)
    return [
        {
            **ours,
            "id": str(one.id),
            **one.body,
            "evses": [_evse(point) for point in points[one.id] if gone_too or not point.removed],
            "last_updated": moment(
                max([one.updated_at, *(point.updated_at for point in points[one.id])])
            ),
        }
        for one, _ in found
    ]


def _evse(point: RoamingObject) -> Json:
    body = dict(point.body)
    if point.removed:
        # The number on the station may be at another location by now.
        body.pop("evse_id")
        body["status"] = "REMOVED"
    at = moment(point.updated_at)
    connectors = [{**one, "last_updated": at} for one in body["connectors"]]
    return {"uid": str(point.id), **body, "connectors": connectors, "last_updated": at}
