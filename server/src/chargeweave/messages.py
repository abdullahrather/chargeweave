"""What a station and the gateway said to each other, for finding out what went wrong."""

import re
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from chargeweave.inventory import find_station
from chargeweave.models import ChargingSession
from chargeweave.problems import not_found, problems
from chargeweave.tenancy import InOrganisation


class AnswerOut(BaseModel):
    at: datetime
    error: bool
    content: str


class MessageOut(BaseModel):
    id: UUID
    at: datetime = Field(description="When the gateway got or sent it, by the server's clock.")
    from_station: bool
    action: str | None = Field(description="Null if it isn't a valid OCPP message.")
    content: str = Field(
        description="Exactly as it was sent, but with *** for card numbers if a technician asks."
    )
    answer: AnswerOut | None = Field(description="What the other side said to it.")


# A request is [2, id, action, payload], an answer [3, id, payload] and an error [4, id, …].
# Everything that isn't an answer is listed, also what is no OCPP at all. The answer has the same id
# and comes from the other side within two minutes, and only those are searched: the ids of the rows
# start with the time. In OCPP 1.6 the number of a session is in the answer to its start.
_MESSAGES = text("""
    SELECT request.id, request.created_at AS at, request.from_station, request.content,
        request.message ->> 2 AS action, answer.created_at AS answered_at, answer.content AS answer,
        answer.message ->> 0 = '4' AS error
    FROM (
        SELECT *, CASE WHEN content IS JSON ARRAY THEN content::json END AS message
        FROM station_messages
        WHERE organisation_id = :organisation AND station_id = :station
    ) AS request
    LEFT JOIN LATERAL (
        SELECT created_at, content, message FROM (
            SELECT *, CASE WHEN content IS JSON ARRAY THEN content::json END AS message
            FROM station_messages
            WHERE organisation_id = :organisation AND station_id = :station
                AND id > request.id
                AND id < first_id_at(request.created_at + interval '2 minutes')
                AND from_station <> request.from_station
        ) AS later
        WHERE message ->> 0 IN ('3', '4') AND message ->> 1 = request.message ->> 1
        ORDER BY id LIMIT 1
    ) AS answer ON true
    WHERE coalesce(request.message ->> 0, '') NOT IN ('3', '4')
        AND (CAST(:before AS uuid) IS NULL OR request.id < CAST(:before AS uuid))
        AND request.from_station = coalesce(CAST(:from_station AS boolean), request.from_station)
        AND (CAST(:action AS text) IS NULL
            OR lower(request.message ->> 2) = lower(CAST(:action AS text)))
        AND (CAST(:transaction AS text) IS NULL OR (
            request.id >= first_id_at(CAST(:since AS timestamptz))
            AND CAST(:transaction AS text) IN (
                request.message -> 3 ->> 'transactionId',
                request.message -> 3 -> 'transactionInfo' ->> 'transactionId',
                answer.message -> 2 ->> 'transactionId'
            )
        ))
    ORDER BY request.id DESC LIMIT :limit
""")

router = APIRouter(
    prefix="/organisations/{organisation_id}/stations/{station_id}/messages", tags=["Stations"]
)


# Where OCPP has card numbers, in all versions. Also inside of a text that holds JSON itself, in
# what is cut off, and as Python writes it, which our own answers to wrong messages have.
_CARD = re.compile(
    r"""((?:parentIdTag|idTag|idToken|additionalIdToken)\\*["']\s*:\s*\\*["'])([^"'\\]+)""",
    re.IGNORECASE,
)


def _without_cards(asked: str, answer: str | None) -> tuple[str, str | None]:
    """Technicians see no card numbers."""
    numbers = {match[2] for match in _CARD.finditer(asked)}

    def hide(content: str) -> str:
        return _CARD.sub(r"\1***", content)

    if answer is None:
        return hide(asked), None
    shown = hide(answer)
    if answer.lstrip().startswith("[4"):
        # What was wrong is said with the value itself.
        for number in numbers:
            shown = shown.replace(number, "***")
    return hide(asked), shown


def _made_at(uuid7: UUID) -> datetime:
    return datetime.fromtimestamp((uuid7.int >> 80) / 1000, UTC)


@router.get(
    "",
    operation_id="listMessages",
    summary="What a station and the gateway said in the last 30 days, newest first "
    "(everyone but viewers)",
    description="Each message comes with its answer. Signs of life are not kept.",
    responses=problems(401, 403, 404, 422),
)
async def list_messages(
    tenant: InOrganisation,
    station_id: UUID,
    action: Annotated[
        str | None, Query(max_length=100, description="In the words of OCPP, such as Authorize.")
    ] = None,
    from_station: Annotated[bool | None, Query(description="False: from the gateway.")] = None,
    session_id: Annotated[
        UUID | None, Query(description="Only what was said about this charging session.")
    ] = None,
    before: Annotated[
        UUID | None, Query(description="The last message of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[MessageOut]:
    # Messages hold card numbers, which viewers must not see.
    async with tenant.may("stations.operate") as db:
        await find_station(db, tenant.id, station_id)
        session = None
        if session_id:
            session = await db.scalar(
                select(ChargingSession).where(
                    ChargingSession.organisation_id == tenant.id,
                    ChargingSession.station_id == station_id,
                    ChargingSession.id == session_id,
                )
            )
            if session is None:
                raise not_found()
        rows = await db.execute(
            _MESSAGES,
            {
                "organisation": tenant.id,
                "station": station_id,
                "action": action,
                "from_station": from_station,
                "transaction": session.transaction_id if session else None,
                # The session's id was made when the server first heard of it.
                "since": _made_at(session.id) - timedelta(minutes=2) if session else None,
                "before": before,
                "limit": limit,
            },
        )
        found = []
        for row in rows:
            content, answer = row.content, row.answer
            if "business.see" not in tenant.permissions:
                content, answer = _without_cards(content, answer)
            found.append(
                MessageOut(
                    id=row.id,
                    at=row.at,
                    from_station=row.from_station,
                    action=row.action,
                    content=content,
                    answer=AnswerOut(at=row.answered_at, error=row.error, content=answer)
                    if answer is not None
                    else None,
                )
            )
        return found
