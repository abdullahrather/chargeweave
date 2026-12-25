"""All that an organisation has stored, to take along, and deleting it."""

import io
import logging
import zipfile
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import (
    ColumnElement,
    FromClause,
    LargeBinary,
    Select,
    Table,
    Text,
    and_,
    func,
    or_,
    select,
)

from chargeweave.accounts import AccountMails, Me
from chargeweave.background import empty_deleted
from chargeweave.database import Database, Sessions
from chargeweave.models import (
    AuditEntry,
    Base,
    Logo,
    Membership,
    Organisation,
    Partner,
    Payment,
    TicketPhoto,
    User,
)
from chargeweave.passkeys import RequireConfirmed
from chargeweave.problems import Problem, problems
from chargeweave.rate_limits import Limit, require
from chargeweave.sso import as_owner
from chargeweave.tenancy import InOrganisation, ask_as, enter

log = logging.getLogger(__name__)

EXPORT_LIMIT = Limit("export-organisation", tries=10, window=timedelta(days=1))

# Conversations are only for whoever had them, and sign-ins that go on are nobody's business.
LEFT_OUT = {"conversations", "questions", "sso_sign_ins"}
# Besides everything in bytes, which is hashes, encrypted secrets and pictures.
SECRET = {"payments": {"phone"}}
ROWS_AT_ONCE = 500

READ_ME = """\
All that {name} had stored in Chargeweave on {day}.

data/     one file per table, with one JSON object per line
photos/   photos of tickets, by their id in data/ticket_photos.jsonl
logos/    by their id in data/logos.jsonl

data/people.jsonl has the names behind the ids of people. API keys are in it too, without an
email address. Passwords, keys, tokens and other
secrets are left out, and so are conversations with the assistant: only whoever had them sees
them, and gets them with a copy of their own data.
"""


class _Pieces(io.RawIOBase):
    """What the ZIP file has got since the last time."""

    def __init__(self) -> None:
        self._pieces = bytearray()

    def writable(self) -> bool:
        return True

    def write(self, data: Any, /) -> int:
        self._pieces += data
        return len(data)

    def take(self) -> bytes:
        pieces = bytes(self._pieces)
        self._pieces.clear()
        return pieces


def tables() -> list[Table]:
    return [
        table
        for table in Base.metadata.sorted_tables
        if "organisation_id" in table.c and table.name not in LEFT_OUT
    ]


def shown(table: FromClause) -> list[ColumnElement[Any]]:
    """The columns that are no secrets."""
    return [
        column
        for column in table.c
        if not isinstance(column.type, LargeBinary)
        and column.name not in SECRET.get(cast(Table, table).name, set())
    ]


def _files(organisation: UUID) -> list[tuple[str, Select[Any]]]:
    """Which rows go into which file. Whoever asks can see their memberships elsewhere too."""
    member = and_(Membership.user_id == User.id, Membership.organisation_id == organisation)
    named = select(AuditEntry.actor_id).where(AuditEntry.organisation_id == organisation)
    people = (
        select(User.id, User.name, Membership.user_id.is_not(None).label("member"), User.email)
        .outerjoin(Membership, member)
        .where(or_(Membership.user_id.is_not(None), User.id.in_(named)))
        .order_by(User.id)
    )
    files: list[tuple[str, Select[Any]]] = [("people", people)]
    own = select(*shown(Organisation.__table__)).where(Organisation.id == organisation)
    files.append(("organisation", own))
    for table in tables():
        rows = select(*shown(table)).where(table.c.organisation_id == organisation)
        files.append((table.name, rows.order_by(*table.primary_key.columns)))
    return files


async def _zipped(sessions: Sessions, tenant: InOrganisation, name: str) -> AsyncIterator[bytes]:
    pieces = _Pieces()
    async with sessions.begin() as db:
        # Everything as it was at one moment, however long this takes.
        await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        await ask_as(db, tenant.user.id)
        await enter(db, tenant.id)
        with zipfile.ZipFile(pieces, "w", zipfile.ZIP_DEFLATED) as archive:
            today = datetime.now(UTC).date()
            archive.writestr("READ ME.txt", READ_ME.format(name=name, day=today))
            for file, query in _files(tenant.id):
                rows = query.subquery()
                lines = select(func.row_to_json(rows.table_valued()).cast(Text))
                found = await db.stream_scalars(lines.execution_options(yield_per=ROWS_AT_ONCE))
                with archive.open(f"data/{file}.jsonl", "w", force_zip64=True) as entry:
                    async for some in found.partitions():
                        entry.write("".join(f"{line}\n" for line in some).encode())
                        yield pieces.take()
            for folder, kind, model in (("photos", "jpg", TicketPhoto), ("logos", "png", Logo)):
                own = select(model.id, model.image).where(model.organisation_id == tenant.id)
                pictures = await db.stream(own.execution_options(yield_per=1))
                async for picture, content in pictures:
                    # They are compressed already.
                    archive.writestr(f"{folder}/{picture}.{kind}", content, zipfile.ZIP_STORED)
                    yield pieces.take()
        yield pieces.take()


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Organisations"])


@router.get(
    "/export",
    operation_id="exportOrganisation",
    summary="All that the organisation has stored, as a ZIP file (owners)",
    description="One file per table, with a JSON object per line, and the photos. Secrets are left"
    " out. At most 10 a day.",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/zip": {}}}} | problems(401, 403, 404, 422, 429),
)
async def export_organisation(tenant: InOrganisation, sessions: Database) -> StreamingResponse:
    async with as_owner(tenant) as db:
        name = (await db.get_one(Organisation, tenant.id)).name
    await require(sessions, EXPORT_LIMIT, str(tenant.id))
    return StreamingResponse(
        _zipped(sessions, tenant, name),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="chargeweave-organisation.zip"'},
    )


@router.delete(
    "",
    status_code=204,
    operation_id="deleteOrganisation",
    summary="Delete the organisation with all it has stored (owners)",
    description="Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`."
    " 409 `payments_open` while a guest's payment isn't settled, and `partners_connected` while"
    " there are roaming partners. Export it first: only the ledger, invoices, payments and"
    " statements stay, where nobody reaches them, until 10 whole years have passed.",
    responses=problems(401, 403, 404, 409, 422),
)
async def delete_organisation(
    current: RequireConfirmed, tenant: InOrganisation, request: Request, mails: AccountMails
) -> None:
    sessions, background = request.app.state.sessions, request.app.state.background
    async with as_owner(tenant) as db:
        open_ = or_(Payment.look_at.is_not(None), Payment.state == "reserved")
        if await db.scalar(select(Payment.id).where(open_).limit(1)):
            raise Problem(409, "payments_open", "A guest's payment isn't settled yet.")
        if await db.scalar(select(Partner.id).where(Partner.state == "connected").limit(1)):
            raise Problem(409, "partners_connected", "End the roaming partnerships first.")
        name = (await db.get_one(Organisation, tenant.id)).name
        owners = await db.scalars(
            select(User)
            .join(Membership, Membership.user_id == User.id)
            .where(Membership.organisation_id == tenant.id, Membership.role == "owner")
        )
        told = [Me.of(owner) for owner in owners]
        await db.execute(select(func.delete_organisation(tenant.id)))
    log.info("organisation %s was deleted by %s", tenant.id, current.user.id)
    for owner in told:
        mails.organisation_deleted(owner, name, current.user.name)
    # If this fails, the hourly clean-up goes on with it.
    background.run("emptying a deleted organisation", empty_deleted(sessions))
