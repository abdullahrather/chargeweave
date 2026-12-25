"""How an AI model comes to an answer: it asks for lookups until it knows enough.

Nothing is open in the database meanwhile.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from datetime import timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from chargeweave import watching
from chargeweave.ai.lookups import Lookups, by_our_clock
from chargeweave.ai.model import Call, Found, Garbled, Message, Model, NoAnswer, Reply, Tool, said
from chargeweave.database import Sessions
from chargeweave.models import Organisation
from chargeweave.problems import Problem
from chargeweave.rate_limits import Limit, require
from chargeweave.tenancy import Tenant

log = logging.getLogger(__name__)

# How often the model may ask for lookups before it has to answer.
ROUNDS = 12
ENOUGH = "No more lookups. Answer with what you have, and say what is missing."
# How often the model is reminded to say something.
REMINDERS = 2
MOST_TIME = timedelta(minutes=5)
# Says that the connection still works, also to the proxies in between.
QUIET_SECONDS = 15.0


class Lookup(BaseModel):
    operation: str = Field(description="The operation of this API, such as getUsage.")
    arguments: dict[str, Any] = Field(description="What it was asked with.")


class AnswerEvent(BaseModel):
    kind: Literal["lookup", "text", "again", "done", "failed"] = Field(
        description="lookup: something is looked up. text: more of the answer. again: what came as"
        " text so far was not the answer. done: that was all. failed: there is no answer."
    )
    text: str | None = None
    lookup: Lookup | None = None
    conversation_id: UUID | None = Field(
        default=None, description="When it is done, if it was a question."
    )
    investigation_id: UUID | None = Field(
        default=None, description="When it is done, if it was an investigation."
    )
    reason: (
        Literal["refused", "too_long", "busy", "unreachable", "not_set_up", "failed", "went_on"]
        | None
    ) = Field(
        default=None,
        description="Why it failed. refused: the model doesn't want to answer that. too_long: it"
        " took too long or too much. went_on: another question of the same conversation was"
        " answered meanwhile.",
    )


class Events(StreamingResponse):
    media_type = "text/event-stream"


type Tell = Callable[[AnswerEvent], None]


async def _events(work: Callable[[Tell], Awaitable[AnswerEvent]]) -> AsyncIterator[str]:
    """Server-sent events. If nobody reads them any more, the work stops."""
    news: asyncio.Queue[AnswerEvent | None] = asyncio.Queue()

    async def finish() -> None:
        try:
            async with asyncio.timeout(MOST_TIME.total_seconds()):
                last = await work(news.put_nowait)
        except NoAnswer as error:
            last = AnswerEvent(kind="failed", reason=error.reason)
        except TimeoutError:
            last = AnswerEvent(kind="failed", reason="too_long")
        except Exception:
            log.exception("the AI gave no answer")
            last = AnswerEvent(kind="failed", reason="failed")
        news.put_nowait(last)
        news.put_nowait(None)

    task = asyncio.create_task(finish())
    try:
        while True:
            try:
                async with asyncio.timeout(QUIET_SECONDS):
                    event = await news.get()
            except TimeoutError:
                yield ": still here\n\n"
                continue
            if event is None:
                return
            yield f"data: {event.model_dump_json(exclude_none=True)}\n\n"
    finally:
        task.cancel()


def answer_with(work: Callable[[Tell], Awaitable[AnswerEvent]]) -> Events:
    """The work says what it does as it goes, and gives the last event."""
    return Events(_events(work), headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


class Looking:
    """One question, from the first lookup to the answer."""

    def __init__(
        self,
        model: Model,
        lookups: Lookups,
        tenant: Tenant,
        authorization: str,
        instructions: str,
        tools: Sequence[Tool],
        tell: Tell,
    ) -> None:
        self._model = model
        self._lookups = lookups
        self._tenant = tenant
        self._authorization = authorization
        self._instructions = instructions
        self._tools = tools
        self._tell = tell
        self._reminders = 0
        self.lookups: list[Lookup] = []
        self.input_tokens = 0
        self.output_tokens = 0

    async def answer(self, messages: Sequence[Message]) -> tuple[str, list[Message]]:
        """The answer, and everything that was said until then."""
        try:
            return await self._answer([*messages])
        finally:
            model = self._model.name
            watching.ai_tokens.add(self.input_tokens, {"kind": "input", "model": model})
            watching.ai_tokens.add(self.output_tokens, {"kind": "output", "model": model})
            log.info(
                "asked the AI: %d lookups, %d tokens in, %d out",
                len(self.lookups),
                self.input_tokens,
                self.output_tokens,
            )

    async def _answer(self, messages: list[Message]) -> tuple[str, list[Message]]:
        # Once more than there may be lookups: for the answer after the last ones.
        for left in range(ROUNDS, -1, -1):
            text, reply = await self._reply(messages)
            if text.strip() or reply.calls:
                # Models don't take back a message with nothing in it.
                messages.append(reply.message)
            if not reply.calls:
                if more := self.not_yet(text):
                    messages.append(said(more))
                    continue
                return text, messages
            if text:
                self._tell(AnswerEvent(kind="again"))
            found = await asyncio.gather(*map(self.take, reply.calls))
            if self.is_done():
                return text, messages
            if left == 1:
                found = [*found[:-1], _with_more(found[-1], ENOUGH)]
            messages += self._model.results(found)
        raise NoAnswer("too_long")

    def not_yet(self, text: str) -> str | None:
        """What to say to the model if this isn't the answer yet."""
        return None if text.strip() else self.remind("You haven't said anything. Answer now.")

    def remind(self, text: str) -> str:
        if self._reminders == REMINDERS:
            raise NoAnswer("failed")
        self._reminders += 1
        return text

    def is_done(self) -> bool:
        """Whether nothing more has to be said after these lookups."""
        return False

    async def _reply(self, messages: Sequence[Message]) -> tuple[str, Reply]:
        for _ in range(3):
            text = ""
            try:
                async for part in self._model.say(self._instructions, self._tools, messages):
                    if isinstance(part, Reply):
                        self.input_tokens += part.input_tokens
                        self.output_tokens += part.output_tokens
                        return text, part
                    text += part
                    self._tell(AnswerEvent(kind="text", text=part))
            except Garbled:
                pass
            if text:
                self._tell(AnswerEvent(kind="again"))
        raise NoAnswer("failed")

    async def take(self, call: Call) -> Found:
        # Only what was offered: the rest would be refused anyway, but not everything says why.
        if call.name not in {tool.name for tool in self._tools}:
            return Found(call.id, f"There is no {call.name}.", failed=True)
        worked, answer = await self._lookups.look_up(
            call.name, call.arguments, self._tenant.id, self._authorization
        )
        if worked:
            answer = self.seen(call, answer)
            lookup = Lookup(operation=call.name, arguments=call.arguments)
            if lookup not in self.lookups:
                self.lookups.append(lookup)
                self._tell(AnswerEvent(kind="lookup", lookup=lookup))
        text = answer if isinstance(answer, str) else written(answer)
        return Found(call.id, by_our_clock(text), failed=not worked)

    def seen(self, call: Call, answer: Any) -> Any:
        """What the model gets to read of what was found."""
        return answer


def _with_more(found: Found, text: str) -> Found:
    return Found(found.id, f"{found.text}\n\n{text}", found.failed)


def written(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def model_of(request: Request) -> Model:
    model: Model | None = request.app.state.ai
    if model is None:
        raise Problem(409, "no_assistant", "This server isn't set up for it.")
    return model


def lookups_of(request: Request) -> Lookups:
    """Made with the first question, when the app has all its operations."""
    state = request.app.state
    if state.lookups is None:
        state.lookups = Lookups(request.app)
    lookups: Lookups = state.lookups
    return lookups


def must_be_on(organisation: Organisation) -> None:
    if not organisation.assistant:
        raise Problem(409, "assistant_is_off", "The organisation hasn't turned it on.")


async def count_question(request: Request, tenant: Tenant) -> None:
    """Each one costs money, whoever pays for the model."""
    sessions: Sessions = request.app.state.sessions
    limit = Limit("question", request.app.state.ai_questions_a_day, timedelta(days=1))
    await require(sessions, limit, str(tenant.id))
