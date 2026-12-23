import logging
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from chargeweave.database import UNREACHABLE, ping

log = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])


class Health(BaseModel):
    database: Literal["ok", "unreachable"]


@router.get(
    "/healthz",
    operation_id="getHealth",
    summary="Whether the server can reach its database",
    response_description="The database answers.",
    responses={503: {"model": Health, "description": "The database does not answer."}},
)
async def get_health(request: Request, response: Response) -> Health:
    try:
        await ping(request.app.state.engine)
    except UNREACHABLE as error:
        log.error("database unreachable: %r", error)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Health(database="unreachable")
    return Health(database="ok")
