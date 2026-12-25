"""The two ways to an AI model, with their real libraries and a connection that is made up."""

import asyncio
import json
from collections.abc import AsyncIterator, Sequence
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import PostgresDsn, SecretStr

from chargeweave.ai.choose import model_of
from chargeweave.ai.claude import Claude
from chargeweave.ai.compatible import Compatible
from chargeweave.ai.model import Call, Found, Garbled, Message, Model, NoAnswer, Reply, Tool, said
from chargeweave.config import Settings

SITES = Tool("listSites", "All sites.", {"type": "object", "properties": {}})


class Wire:
    """Answers each request with the next of these, and keeps what was asked."""

    def __init__(self, *answers: httpx2.Response | Exception) -> None:
        self._answers = [*answers]
        self.asked: list[Any] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.asked.append(json.loads(request.content))
        self.headers = request.headers
        answer = self._answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def claude(wire: Wire) -> Claude:
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(wire))
    return Claude(anthropic.AsyncAnthropic(api_key="key", http_client=client, max_retries=0))


def compatible(wire: Wire) -> Compatible:
    url = "http://ollama.test/v1"
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(wire), base_url=url)
    return Compatible(client, "small")


def hear(model: Model, messages: Sequence[Message]) -> tuple[str, Reply]:
    async def listen() -> tuple[str, Reply]:
        text = ""
        parts: AsyncIterator[str | Reply] = model.say("Be brief.", [SITES], messages)
        async for part in parts:
            if isinstance(part, Reply):
                return text, part
            text += part
        raise AssertionError("it never ended")

    return asyncio.run(listen())


def events(*data: dict[str, Any]) -> httpx2.Response:
    body = "".join(f"event: {one['type']}\ndata: {json.dumps(one)}\n\n" for one in data)
    return httpx2.Response(200, text=body, headers={"Content-Type": "text/event-stream"})


def from_claude(stop: str, *blocks: tuple[dict[str, Any], list[dict[str, Any]]]) -> httpx2.Response:
    """A stream as the API sends it."""
    usage = {
        "input_tokens": 5,
        "cache_creation_input_tokens": 20,
        "cache_read_input_tokens": 300,
        "output_tokens": 1,
    }
    message: dict[str, Any] = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-6",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": usage,
    }
    parts: list[dict[str, Any]] = [{"type": "message_start", "message": message}]
    for index, (block, deltas) in enumerate(blocks):
        parts.append({"type": "content_block_start", "index": index, "content_block": block})
        parts += [{"type": "content_block_delta", "index": index, "delta": d} for d in deltas]
        parts.append({"type": "content_block_stop", "index": index})
    end = {"stop_reason": stop, "stop_sequence": None}
    parts.append({"type": "message_delta", "delta": end, "usage": {"output_tokens": 42}})
    return events(*parts, {"type": "message_stop"})


def text_block(*pieces: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    return {"type": "text", "text": ""}, [{"type": "text_delta", "text": p} for p in pieces]


THOUGHT = (
    {"type": "thinking", "thinking": "", "signature": ""},
    [{"type": "signature_delta", "signature": "c2lnbmVk"}],
)
WANTS_SITES = (
    {"type": "tool_use", "id": "toolu_1", "name": "listSites", "input": {}},
    [
        {"type": "input_json_delta", "partial_json": '{"b": 1, '},
        {"type": "input_json_delta", "partial_json": '"a": 2}'},
    ],
)


def test_claude_looks_up_and_answers() -> None:
    wire = Wire(
        from_claude("tool_use", THOUGHT, WANTS_SITES),
        from_claude("end_turn", text_block("Two ", "sites.")),
    )
    model = claude(wire)
    text, wants = hear(model, [said("How many sites?")])
    assert text == ""
    assert wants.calls == [Call("toolu_1", "listSites", {"b": 1, "a": 2})]
    assert (wants.input_tokens, wants.output_tokens) == (325, 42)

    history = [said("How many sites?"), wants.message, *model.results([Found("toolu_1", "[1,2]")])]
    text, answer = hear(model, history)
    assert text == "Two sites."
    assert answer.calls == []
    first, second = wire.asked
    # What it thought goes back as it came, or the API refuses it.
    assert second["messages"][1]["content"] == [
        {"type": "thinking", "thinking": "", "signature": "c2lnbmVk"},
        {"type": "tool_use", "id": "toolu_1", "name": "listSites", "input": {"b": 1, "a": 2}},
    ]
    assert list(second["messages"][1]["content"][1]["input"]) == ["b", "a"]
    assert second["messages"][2]["content"] == [
        {"type": "tool_result", "tool_use_id": "toolu_1", "content": "[1,2]", "is_error": False}
    ]
    for same in ("model", "system", "tools", "output_config", "fallbacks"):
        assert first[same] == second[same]
    assert first["model"] == "claude-opus-5-6"
    # These are refused by the current models.
    assert not {"temperature", "thinking", "tool_choice"} & first.keys()


@pytest.mark.parametrize(
    ("stop", "reason"),
    [
        ("refusal", "refused"),
        ("max_tokens", "too_long"),
        ("model_context_window_exceeded", "too_long"),
        ("schema_enforcement_failed", "failed"),
    ],
)
def test_claude_stops_without_an_answer(stop: str, reason: str) -> None:
    with pytest.raises(NoAnswer) as stopped:
        hear(claude(Wire(from_claude(stop, WANTS_SITES))), [said("?")])
    assert stopped.value.reason == reason


def error(status: int, kind: str) -> httpx2.Response:
    body = {"type": "error", "error": {"type": kind, "message": "No."}}
    return httpx2.Response(status, json=body)


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (error(401, "authentication_error"), "not_set_up"),
        (error(404, "not_found_error"), "not_set_up"),
        (error(429, "rate_limit_error"), "busy"),
        (error(529, "overloaded_error"), "busy"),
        (error(400, "invalid_request_error"), "failed"),
        (events({"type": "error", "error": {"type": "overloaded_error", "message": ""}}), "busy"),
        (httpx2.ConnectError("no way"), "unreachable"),
    ],
)
def test_claude_cannot_be_asked(answer: httpx2.Response | Exception, reason: str) -> None:
    with pytest.raises(NoAnswer) as stopped:
        hear(claude(Wire(answer)), [said("?")])
    assert stopped.value.reason == reason


def chunks(*parts: dict[str, Any]) -> httpx2.Response:
    body = "".join(f"data: {json.dumps(one)}\n\n" for one in parts) + "data: [DONE]\n\n"
    return httpx2.Response(200, text=body)


def delta(finish: str | None = None, **said: Any) -> dict[str, Any]:
    return {"choices": [{"index": 0, "delta": said, "finish_reason": finish}]}


def test_another_model_looks_up_and_answers() -> None:
    begun = {"index": 0, "id": "c1", "function": {"name": "listSites", "arguments": '{"a"'}}
    more = {"index": 0, "function": {"arguments": ": 1}"}}
    other = {"index": 1, "id": "c2", "function": {"name": "listSites", "arguments": "{"}}
    usage = {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 3}}
    wire = Wire(
        chunks(
            delta(tool_calls=[begun]), delta(tool_calls=[more, other]), delta("tool_calls"), usage
        ),
        chunks(delta(content="Two "), delta(content="sites."), delta("stop"), usage),
    )
    model = compatible(wire)
    text, wants = hear(model, [said("How many sites?")])
    assert text == ""
    # What can't be read goes on as it is, and the lookup says what is wrong with it.
    assert wants.calls == [Call("c1", "listSites", {"a": 1}), Call("c2", "listSites", "{")]
    assert (wants.input_tokens, wants.output_tokens) == (7, 3)
    results = model.results([Found("c1", "[1,2]"), Found("c2", "No.", failed=True)])
    text, answer = hear(model, [said("How many sites?"), wants.message, *results])
    assert text == "Two sites."
    assert answer.message == {"role": "assistant", "content": "Two sites."}
    sent = wire.asked[1]["messages"]
    assert sent[0] == {"role": "system", "content": "Be brief."}
    assert sent[2]["tool_calls"][0]["function"] == {"name": "listSites", "arguments": '{"a": 1}'}
    assert sent[3] == {"role": "tool", "tool_call_id": "c1", "content": "[1,2]"}


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (httpx2.Response(401), "not_set_up"),
        (httpx2.Response(503), "busy"),
        (httpx2.Response(400), "failed"),
        (httpx2.ConnectError("no way"), "unreachable"),
        (chunks(delta("length", content="Two")), "too_long"),
        (chunks(delta("content_filter")), "refused"),
        # The connection broke off.
        (chunks(delta(content="Two")), "unreachable"),
    ],
)
def test_another_model_gives_no_answer(answer: httpx2.Response | Exception, reason: str) -> None:
    with pytest.raises(NoAnswer) as stopped:
        hear(compatible(Wire(answer)), [said("?")])
    assert stopped.value.reason == reason


def test_another_model_talks_nonsense() -> None:
    with pytest.raises(Garbled):
        hear(compatible(Wire(httpx2.Response(200, text="data: {oh\n\n"))), [said("?")])


def test_what_the_settings_mean() -> None:
    def chosen(**given: Any) -> Model | None:
        url = PostgresDsn("postgresql://a:b@localhost/c")
        nothing: dict[str, Any] = {"anthropic_api_key": SecretStr(""), "ai_url": "", "ai_model": ""}
        return model_of(Settings(database_url=url, **(nothing | given)))

    assert chosen() is None
    usual = chosen(anthropic_api_key=SecretStr("key"))
    assert usual
    assert (usual.provider, usual.name) == ("Anthropic", "claude-opus-5-6")
    own = chosen(ai_url="http://ollama.test/v1", ai_model="small")
    assert own
    assert (own.provider, own.name) == ("ollama.test", "small")
    with pytest.raises(ValueError, match="AI_MODEL"):
        chosen(ai_url="http://ollama.test/v1")
