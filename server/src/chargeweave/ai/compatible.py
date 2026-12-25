"""Any model behind the interface that OpenAI began and many others speak, such as Ollama."""

import json
import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx2

from chargeweave.ai.model import Call, Found, Garbled, Message, NoAnswer, Reply, Tool

log = logging.getLogger(__name__)


class Compatible:
    def __init__(self, client: httpx2.AsyncClient, name: str) -> None:
        """The client knows the address, up to /v1, and the key."""
        self._client = client
        self.name = name
        self.provider = client.base_url.host

    async def say(
        self, instructions: str, tools: Sequence[Tool], messages: Sequence[Message]
    ) -> AsyncIterator[str | Reply]:
        body = {
            "model": self.name,
            "messages": [{"role": "system", "content": instructions}, *messages],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.schema,
                    },
                }
                for tool in tools
            ],
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        text = ""
        calls: dict[int, dict[str, str]] = {}
        usage: dict[str, Any] = {}
        ended = None
        try:
            async for part in self._parts(body):
                usage = part.get("usage") or usage
                for choice in part.get("choices", [])[:1]:
                    ended = choice.get("finish_reason") or ended
                    delta = choice.get("delta") or {}
                    if piece := delta.get("content"):
                        text += piece
                        yield piece
                    for call in delta.get("tool_calls") or []:
                        so_far = calls.setdefault(
                            call.get("index", 0), {"id": "", "name": "", "arguments": ""}
                        )
                        so_far["id"] = call.get("id") or so_far["id"]
                        function = call.get("function") or {}
                        so_far["name"] += function.get("name") or ""
                        so_far["arguments"] += function.get("arguments") or ""
        except httpx2.HTTPError as error:
            log.warning("%s gave no answer: %r", self.provider, error)
            raise NoAnswer("unreachable") from error
        except (ValueError, AttributeError, TypeError) as error:
            raise Garbled from error
        if ended == "length":
            raise NoAnswer("too_long")
        if ended == "content_filter":
            raise NoAnswer("refused")
        if ended is None:
            raise NoAnswer("unreachable")
        message: Message = {"role": "assistant", "content": text}
        if calls:
            message["tool_calls"] = [
                {
                    "id": call["id"],
                    "type": "function",
                    "function": {"name": call["name"], "arguments": call["arguments"]},
                }
                for call in calls.values()
            ]
        yield Reply(
            message=message,
            calls=[
                Call(call["id"], call["name"], _parsed(call["arguments"]))
                for call in calls.values()
            ],
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
        )

    async def _parts(self, body: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        async with self._client.stream("POST", "chat/completions", json=body) as answer:
            if answer.status_code != 200:
                why = (await answer.aread()).decode(errors="replace")[:500]
                log.warning("%s answered with %s: %s", self.provider, answer.status_code, why)
                match answer.status_code:
                    case 401 | 403 | 404:
                        raise NoAnswer("not_set_up")
                    case 429 | 500 | 502 | 503 | 504:
                        raise NoAnswer("busy")
                raise NoAnswer("failed")
            async for line in answer.aiter_lines():
                data = line.removeprefix("data:").strip()
                if line.startswith("data:") and data != "[DONE]":
                    yield json.loads(data)

    def results(self, found: Sequence[Found]) -> list[Message]:
        # There is no place to say that it went wrong but the text.
        return [{"role": "tool", "tool_call_id": one.id, "content": one.text} for one in found]


def _parsed(arguments: str) -> Any:
    try:
        return json.loads(arguments or "{}")
    except ValueError:
        return arguments
