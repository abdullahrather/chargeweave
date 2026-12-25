"""Claude, through Anthropic's own library."""

import logging
from collections.abc import AsyncIterator, Sequence

import anthropic
from anthropic.types.beta import BetaMessageParam, BetaToolParam

from chargeweave.ai.model import Call, Found, Garbled, Message, NoAnswer, Reason, Reply, Tool

log = logging.getLogger(__name__)

MODEL = "claude-opus-5-6"
# What it thinks counts too.
MOST_TOKENS = 64_000


def _reason(error: anthropic.APIError) -> Reason:
    match error:
        case anthropic.APIConnectionError():
            return "unreachable"
        case (
            anthropic.AuthenticationError()
            | anthropic.PaymentRequiredError()
            | anthropic.PermissionDeniedError()
            | anthropic.NotFoundError()
        ):
            return "not_set_up"
        case anthropic.RateLimitError() | anthropic.InternalServerError():
            return "busy"
        # In the middle of an answer, the status is still 200.
        case anthropic.APIStatusError(type="overloaded_error" | "rate_limit_error" | "api_error"):
            return "busy"
    return "failed"


class Claude:
    provider = "Anthropic"

    def __init__(self, client: anthropic.AsyncAnthropic, name: str = MODEL) -> None:
        self._client = client
        self.name = name

    async def say(
        self, instructions: str, tools: Sequence[Tool], messages: Sequence[Message]
    ) -> AsyncIterator[str | Reply]:
        offered: list[BetaToolParam] = [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.schema,
                "eager_input_streaming": True,
            }
            for tool in tools
        ]
        history: list[BetaMessageParam] = [*messages]  # type: ignore[list-item]
        try:
            async with self._client.beta.messages.stream(
                model=self.name,
                max_tokens=MOST_TOKENS,
                # The same for everybody with the same permissions, so it is paid for in full once.
                system=[
                    {
                        "type": "text",
                        "text": instructions,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                cache_control={"type": "ephemeral"},
                tools=offered,
                messages=history,
                output_config={"effort": "medium"},
                # If its safety check stops an answer by mistake, another Claude model tries.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                async for event in stream:
                    if event.type == "text":
                        yield event.text
                whole = await stream.get_final_message()
        except anthropic.APIError as error:
            log.warning("Claude gave no answer: %s: %s", type(error).__name__, error.message[:500])
            raise NoAnswer(_reason(error)) from error
        except ValueError as error:
            raise Garbled from error
        match whole.stop_reason:
            case "tool_use" | "end_turn":
                pass
            case "refusal":
                raise NoAnswer("refused")
            case "max_tokens" | "model_context_window_exceeded":
                raise NoAnswer("too_long")
            case _:
                log.warning("Claude stopped with %s", whole.stop_reason)
                raise NoAnswer("failed")
        content = whole.to_dict(mode="json")["content"]
        usage = whole.usage
        yield Reply(
            message={"role": "assistant", "content": content},
            calls=[
                Call(block.id, block.name, block.input)
                for block in whole.content
                if block.type == "tool_use" and whole.stop_reason == "tool_use"
            ],
            input_tokens=usage.input_tokens
            + (usage.cache_creation_input_tokens or 0)
            + (usage.cache_read_input_tokens or 0),
            output_tokens=usage.output_tokens,
        )

    def results(self, found: Sequence[Found]) -> list[Message]:
        content = [
            {
                "type": "tool_result",
                "tool_use_id": one.id,
                "content": one.text,
                "is_error": one.failed,
            }
            for one in found
        ]
        return [{"role": "user", "content": content}]
