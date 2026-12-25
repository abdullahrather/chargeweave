"""What the server needs of an AI model, whoever runs it."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

# As the provider wants it. It is sent back exactly as it was, so nobody else looks into it.
type Message = dict[str, Any]
type Reason = Literal["refused", "too_long", "busy", "unreachable", "not_set_up", "failed"]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    # JSON Schema of an object.
    schema: dict[str, Any]


@dataclass(frozen=True)
class Call:
    """The model wants something looked up."""

    id: str
    name: str
    arguments: Any


@dataclass(frozen=True)
class Found:
    id: str
    text: str
    failed: bool = False


@dataclass(frozen=True)
class Reply:
    """What the model said, once it has said all of it."""

    message: Message
    # Empty if this is the answer.
    calls: Sequence[Call]
    input_tokens: int
    output_tokens: int


class NoAnswer(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason)
        self.reason: Reason = reason


class Garbled(Exception):
    """The model wrote something that nobody can read. Asking once more may help."""


class Model(Protocol):
    name: str
    # Who gets to read the questions and what was looked up.
    provider: str

    def say(
        self, instructions: str, tools: Sequence[Tool], messages: Sequence[Message]
    ) -> AsyncIterator[str | Reply]:
        """The text as it comes, and the whole reply at the end."""
        ...

    def results(self, found: Sequence[Found]) -> list[Message]: ...


def said(text: str) -> Message:
    """What a person says. All providers take it like this."""
    return {"role": "user", "content": text}
