"""How the API says no: a code for programs, a message for people, and what is wrong per field."""

from typing import Any, Literal

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

type FieldProblem = Literal["required", "invalid", "too_short", "too_long"]


class ProblemBody(BaseModel):
    code: str
    message: str
    fields: dict[str, FieldProblem] | None = None


class Problem(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status = status
        self.body = ProblemBody(code=code, message=message)


def not_found() -> Problem:
    return Problem(404, "not_found", "Not found.")


def too_many_tries() -> Problem:
    return Problem(429, "rate_limited", "Too many tries. Try again later.")


_DESCRIPTIONS = {
    400: "The link is unknown, used or expired.",
    401: "Not signed in, or the sign-in details are wrong.",
    403: "Not allowed.",
    404: "It does not exist, or not for the person asking.",
    409: "It conflicts with how things are now.",
    413: "It is too large.",
    422: "Some fields are missing or not valid.",
    429: "Too many tries.",
    503: "Something that it needs can't be reached. Try again soon.",
}


def problems(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """Describes the given error answers in the API contract."""
    return {s: {"model": ProblemBody, "description": _DESCRIPTIONS[s]} for s in statuses}


async def answer_problem(_: Request, problem: Exception) -> JSONResponse:
    assert isinstance(problem, Problem)  # noqa: S101  # registered for this class only
    return _json(problem.status, problem.body)


async def answer_invalid(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)  # noqa: S101
    fields = {str(e["loc"][-1]): _field_problem(e) for e in error.errors() if len(e["loc"]) > 1}
    return _json(422, ProblemBody(code="invalid", message=_DESCRIPTIONS[422], fields=fields))


def _field_problem(error: Any) -> FieldProblem:
    match error["type"]:
        case "missing":
            return "required"
        case "string_too_short":
            return "required" if error["ctx"]["min_length"] == 1 else "too_short"
        case "string_too_long":
            return "too_long"
        case _:
            return "invalid"


def _json(status: int, body: ProblemBody) -> JSONResponse:
    return JSONResponse(body.model_dump(exclude_none=True), status)
