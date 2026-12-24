"""Where our drivers can charge at partners' stations, what it costs there, and what they do there.

Partners tell us."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import case, delete, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Sessions
from chargeweave.models import PartnerObject
from chargeweave.roaming.handshake import VERSION
from chargeweave.roaming.ocpi import Asking, OcpiError, Route, answer, check, read_json
from chargeweave.roaming.pull import Partner as Connected
from chargeweave.roaming.theirs import Connector, Evse, Location, Owned, Session, Tariff
from chargeweave.roaming.tokens import parties_of
from chargeweave.tenancy import enter

router = APIRouter(prefix="/ocpi", route_class=Route, include_in_schema=False)

UNKNOWN_PLACE = OcpiError(404, 2003, "There is no such location.")
OTHER_ADDRESS = OcpiError(200, 2001, "The address is of something else.")

type Json = dict[str, Any]


@dataclass(frozen=True)
class Address:
    """What the path of a request says that it is about."""

    country: str
    party: str
    id: str
    evse: str | None
    connector: str | None

    def key(self, asking: Asking, kind: str) -> tuple[UUID, UUID, str, str, str, str]:
        whose = (asking.organisation_id, asking.partner_id)
        return (*whose, kind, self.country, self.party, self.id.lower())

    def is_of(self, whole: Owned) -> bool:
        names = (whole.country_code, whole.party_id, whole.id.lower())
        return names == (self.country, self.party, self.id.lower())


def _address(request: Request) -> Address:
    said = request.path_params
    return Address(
        said["country"].upper(),
        said["party"].upper(),
        said["id"],
        said.get("evse"),
        said.get("connector"),
    )


At = Annotated[Address, Depends(_address)]

PLACE = f"/{VERSION}/yours/locations/{{country}}/{{party}}/{{id}}"
TARIFF = f"/{VERSION}/yours/tariffs/{{country}}/{{party}}/{{id}}"
SESSION = f"/{VERSION}/yours/sessions/{{country}}/{{party}}/{{id}}"

KINDS: dict[type[Owned], str] = {Location: "location", Session: "session", Tariff: "tariff"}
UNKNOWN_SESSION = OcpiError(404, 2003, "There is no such session.")


@router.get(PLACE)
@router.get(f"{PLACE}/{{evse}}")
@router.get(f"{PLACE}/{{evse}}/{{connector}}")
async def get_place(request: Request, asking: Connected, at: At) -> Response:
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = await db.get(PartnerObject, at.key(asking, "location"))
    part = _part(found.body, at) if found else None
    if part is None:
        raise UNKNOWN_PLACE
    return answer(part)


@router.put(PLACE)
async def put_place(request: Request, asking: Connected, at: At) -> Response:
    return await _put(request, asking, at, Location)


@router.put(f"{PLACE}/{{evse}}")
@router.put(f"{PLACE}/{{evse}}/{{connector}}")
async def put_part(request: Request, asking: Connected, at: At) -> Response:
    """A charging point or a connector, which can be new."""
    return await _change(request, asking, at, await read_json(request), whole=True)


@router.patch(PLACE)
@router.patch(f"{PLACE}/{{evse}}")
@router.patch(f"{PLACE}/{{evse}}/{{connector}}")
async def patch_place(request: Request, asking: Connected, at: At) -> Response:
    changes = await read_json(request)
    if not isinstance(changes, dict) or "last_updated" not in changes:
        raise OcpiError(200, 2001, "last_updated is missing.")
    return await _change(request, asking, at, changes, whole=False)


@router.get(TARIFF)
async def get_tariff(request: Request, asking: Connected, at: At) -> Response:
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = await db.get(PartnerObject, at.key(asking, "tariff"))
    if found is None:
        raise OcpiError(404, 2003, "There is no such tariff.")
    return answer(found.body)


@router.put(TARIFF)
async def put_tariff(request: Request, asking: Connected, at: At) -> Response:
    return await _put(request, asking, at, Tariff)


@router.delete(TARIFF)
async def delete_tariff(request: Request, asking: Connected, at: At) -> Response:
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        gone = await db.execute(
            delete(PartnerObject)
            .where(
                PartnerObject.partner_id == asking.partner_id,
                PartnerObject.kind == "tariff",
                PartnerObject.country_code == at.country,
                PartnerObject.party_id == at.party,
                PartnerObject.id == at.id.lower(),
            )
            .returning(PartnerObject.id)
        )
        if gone.first() is None:
            raise OcpiError(404, 2003, "There is no such tariff.")
    return answer()


@router.get(SESSION)
async def get_session(request: Request, asking: Connected, at: At) -> Response:
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = await db.get(PartnerObject, at.key(asking, "session"))
    if found is None:
        raise UNKNOWN_SESSION
    return answer(found.body)


@router.put(SESSION)
async def put_session(request: Request, asking: Connected, at: At) -> Response:
    return await _put(request, asking, at, Session)


@router.patch(SESSION)
async def patch_session(request: Request, asking: Connected, at: At) -> Response:
    changes = await read_json(request)
    if not isinstance(changes, dict) or "last_updated" not in changes:
        raise OcpiError(200, 2001, "last_updated is missing.")
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = await db.get(PartnerObject, at.key(asking, "session"), with_for_update=True)
        if found is None:
            raise UNKNOWN_SESSION
        before = Session.model_validate(found.body)
        now = check(Session, {**found.body, **changes})
        if not at.is_of(now):
            raise OTHER_ADDRESS
        if now.last_updated < before.last_updated:
            return answer()  # it was held up, and something newer is there
        if "charging_periods" in changes:
            # OCPI: these are added to the others. One that is sent again isn't another one.
            known = before.charging_periods
            new = [period for period in now.charging_periods if period not in known]
            now = now.model_copy(update={"charging_periods": known + new})
        await save(db, asking.organisation_id, asking.partner_id, [now])
    return answer()


async def _put(
    request: Request,
    asking: Asking,
    at: Address,
    kind: type[Location] | type[Session] | type[Tariff],
) -> Response:
    whole = check(kind, await read_json(request))
    if not at.is_of(whole):
        raise OTHER_ADDRESS
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        if (at.country, at.party) not in await parties_of(db, asking.partner_id):
            raise OcpiError(404, 2001, "You didn't say that you speak for this party.")
        await save(db, asking.organisation_id, asking.partner_id, [whole])
    return answer()


async def _change(
    request: Request, asking: Asking, at: Address, said: Any, *, whole: bool
) -> Response:
    """Of a location or a part of it. With `whole` the part is replaced, or added."""
    if not isinstance(said, dict):
        raise OcpiError(200, 2001, "Not an object.")
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = await db.get(PartnerObject, at.key(asking, "location"), with_for_update=True)
        if found is None:
            raise UNKNOWN_PLACE
        before = _part(found.body, at)
        if before is None and not whole:
            raise UNKNOWN_PLACE
        new = said if whole else {**(before or {}), **said}
        if at.evse is None:
            place = check(Location, new)
            if not at.is_of(place):
                raise OTHER_ADDRESS
        else:
            part: Evse | Connector = (
                check(Evse, new) if at.connector is None else check(Connector, new)
            )
            if _name(part) != (at.connector or at.evse).lower():
                raise OTHER_ADDRESS
            if before and part.last_updated < type(part).model_validate(before).last_updated:
                return answer()  # it was held up, and something newer is there
            place = _with(Location.model_validate(found.body), at, part)
        await save(db, asking.organisation_id, asking.partner_id, [place])
    return answer()


def _name(part: Evse | Connector) -> str:
    return (part.uid if isinstance(part, Evse) else part.id).lower()


def _part(location: Json, at: Address) -> Json | None:
    """The location itself, or the charging point or connector in it."""
    if at.evse is None:
        return location
    evse = _in(location["evses"], "uid", at.evse)
    if evse is None or at.connector is None:
        return evse
    return _in(evse["connectors"], "id", at.connector)


def _in(parts: list[Json], name: str, wanted: str) -> Json | None:
    return next((part for part in parts if part[name].lower() == wanted.lower()), None)


def _with(place: Location, at: Address, part: Evse | Connector) -> Location:
    """What is around it changed as well then."""
    if isinstance(part, Connector):
        found = [evse for evse in place.evses if evse.uid.lower() == (at.evse or "").lower()]
        if not found:
            raise UNKNOWN_PLACE
        around = found[0]
        part = around.model_copy(
            update={
                "connectors": _replaced(around.connectors, part),
                "last_updated": max(around.last_updated, part.last_updated),
            }
        )
    return place.model_copy(
        update={
            "evses": _replaced(place.evses, part),
            "last_updated": max(place.last_updated, part.last_updated),
        }
    )


def _replaced[P: (Evse, Connector)](parts: list[P], new: P) -> list[P]:
    if all(_name(part) != _name(new) for part in parts):
        return parts + [new]  # noqa: RUF005  # mypy doesn't follow the other way
    return [new if _name(part) == _name(new) else part for part in parts]


async def save(
    db: AsyncSession,
    organisation_id: UUID,
    partner_id: UUID,
    objects: Iterable[Location | Session | Tariff],
) -> None:
    # The last one counts if a page has it twice, which one statement couldn't save.
    rows: dict[tuple[str, ...], Json] = {}
    for one in objects:
        kind = KINDS[type(one)]
        rows[kind, one.country_code, one.party_id, one.id.lower()] = {
            "organisation_id": organisation_id,
            "partner_id": partner_id,
            "kind": kind,
            "country_code": one.country_code,
            "party_id": one.party_id,
            "id": one.id.lower(),
            "body": one.model_dump(mode="json", exclude_none=True),
            "changed_at": one.last_updated,
        }
    if not rows:
        return
    new = insert(PartnerObject).values([rows[key] for key in sorted(rows)])
    # Messages can overtake each other. An older one only shows that it still exists.
    newer = new.excluded.changed_at >= PartnerObject.changed_at
    changed = {
        name: case((newer, new.excluded[name]), else_=getattr(PartnerObject, name))
        for name in ("body", "changed_at")
    }
    key = ["organisation_id", "partner_id", "kind", "country_code", "party_id", "id"]
    await db.execute(
        new.on_conflict_do_update(index_elements=key, set_={**changed, "received_at": func.now()})
    )
