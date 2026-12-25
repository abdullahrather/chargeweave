"""Questions about the network. The model is a script, everything around it is real."""

import json
import re
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from chargeweave.ai import looking, lookups
from chargeweave.ai.model import Garbled, NoAnswer

from .conftest import Api

type Script = str | list[tuple[str, Any]] | Exception


@pytest.fixture
def owner_token(api: Api) -> str:
    return api.account("mira@example.com")


@pytest.fixture
def organisation(api: Api, owner_token: str) -> str:
    organisation = api.organisation(owner_token)
    turn(api, organisation, owner_token, on=True)
    return organisation


def turn(api: Api, organisation: str, token: str, *, on: bool, want: int = 204) -> None:
    status, _ = api.call("PUT", f"/organisations/{organisation}/assistant", {"on": on}, token)
    assert status == want


def ask(api: Api, organisation: str, token: str, *script: Script, **body: Any) -> list[Any]:
    """Asks a question, and gives the events of the answer."""
    api.ai.script = [*script]
    answer = api.post(
        f"/organisations/{organisation}/questions",
        200,
        token,
        **({"question": "How are we doing?"} | body),
    )
    events = [json.loads(line.removeprefix("data: ")) for line in answer.split("\n\n") if line]
    assert events[-1]["kind"] in ("done", "failed")
    return events


def read(api: Api) -> list[Any]:
    """What the model was told last, by the lookups."""
    return [one for one in api.ai.asked[-1] if one["role"] == "tool"]


def test_an_answer_that_rests_on_lookups(api: Api, owner_token: str, organisation: str) -> None:
    api.post(f"/organisations/{organisation}/sites", 201, owner_token, name="Hafen", address="Kiel")
    events = ask(
        api,
        organisation,
        owner_token,
        [("listSites", {}), ("listAlarms", {"open": True})],
        "All well.",
    )
    asked = [event["lookup"]["operation"] for event in events if event["kind"] == "lookup"]
    assert sorted(asked) == ["listAlarms", "listSites"]
    assert "".join(e["text"] for e in events if e["kind"] == "text").strip() == "All well."
    sites, alarms = read(api)
    assert json.loads(sites["content"])[0]["name"] == "Hafen"
    assert alarms == {"role": "tool", "content": "[]", "failed": False}

    path = f"/organisations/{organisation}/conversations"
    _, (conversation,) = api.call("GET", path, token=owner_token)
    assert conversation["title"] == "How are we doing?"
    assert conversation["id"] == events[-1]["conversation_id"]
    _, story = api.call("GET", f"{path}/{conversation['id']}", token=owner_token)
    (question,) = story["questions"]
    assert question["answer"].strip() == "All well."
    assert len(question["lookups"]) == 2
    assert story["goes_on"]


def test_a_conversation_goes_on_as_it_was(api: Api, owner_token: str, organisation: str) -> None:
    done = ask(api, organisation, owner_token, [("listSites", {})], "None.")[-1]
    before = api.ai.asked[-1]
    ask(api, organisation, owner_token, "Still none.", conversation_id=done["conversation_id"])
    after = api.ai.asked[-1]
    # Models check that nothing in front of what they thought has changed.
    assert after[: len(before)] == before
    assert after[len(before)] == {"role": "assistant", "content": "None."}
    assert after[-1]["content"].endswith("How are we doing?")
    assert len(after) == len(before) + 2


def test_nothing_is_kept_of_an_answer_that_failed(
    api: Api, owner_token: str, organisation: str
) -> None:
    events = ask(api, organisation, owner_token, NoAnswer("busy"))
    assert events[-1] == {"kind": "failed", "reason": "busy"}
    path = f"/organisations/{organisation}/conversations"
    assert api.call("GET", path, token=owner_token) == (200, [])

    done = ask(api, organisation, owner_token, "Fine.")[-1]
    more = {"conversation_id": done["conversation_id"]}
    ask(api, organisation, owner_token, RuntimeError("broken"), **more)
    ask(api, organisation, owner_token, "Fine again.", **more)
    assert [one["role"] for one in api.ai.asked[-1]] == ["user", "assistant", "user"]


def test_garbled_answers_are_asked_for_again(api: Api, owner_token: str, organisation: str) -> None:
    events = ask(api, organisation, owner_token, Garbled(), "Fine.")
    assert [event["kind"] for event in events] == ["text", "again", "text", "done"]
    assert ask(api, organisation, owner_token, Garbled(), Garbled(), Garbled())[-1] == {
        "kind": "failed",
        "reason": "failed",
    }


def test_the_model_can_correct_what_it_asked_for(
    api: Api, owner_token: str, organisation: str
) -> None:
    site = str(uuid4())
    events = ask(
        api,
        organisation,
        owner_token,
        [
            ("deleteSite", {"site_id": site}),
            ("listMembers", {}),
            ("getForecast", {}),
            ("getForecast", {"site_id": "../members"}),
            ("getForecast", {"site_id": site}),
            ("listSites", {"organisation_id": site}),
            ("listSites", "all"),
            ("getUptime", {"month": "last"}),
        ],
        "I don't know.",
    )
    assert [event["kind"] for event in events if event["kind"] == "lookup"] == []
    results = read(api)
    assert all(one["failed"] for one in results)
    texts = [one["content"] for one in results]
    assert texts[0] == "There is no deleteSite."
    assert texts[1] == "There is no listMembers."
    assert texts[2] == "getForecast needs site_id."
    assert texts[3] == "site_id has to be an id that another lookup gave."
    assert "not_found" in texts[4]
    assert texts[5] == "listSites doesn't take organisation_id."
    assert "month" in texts[7]


def test_a_model_that_says_nothing_is_reminded(
    api: Api, owner_token: str, organisation: str
) -> None:
    look: Script = [("listSites", {})]
    assert ask(api, organisation, owner_token, look, "", "Fine.")[-1]["kind"] == "done"
    # Models don't take back a message with nothing in it.
    assert [one["role"] for one in api.ai.asked[-1]] == ["user", "assistant", "tool", "user"]
    assert ask(api, organisation, owner_token, "", "", "")[-1]["reason"] == "failed"


def test_lookups_come_to_an_end(
    api: Api, owner_token: str, organisation: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(looking, "ROUNDS", 2)
    look: Script = [("listSites", {})]
    assert ask(api, organisation, owner_token, look, look, "Fine.")[-1]["kind"] == "done"
    first, second = read(api)
    assert looking.ENOUGH not in first["content"]
    assert looking.ENOUGH in second["content"]
    assert ask(api, organisation, owner_token, look, look, look)[-1]["reason"] == "too_long"


def test_nobody_learns_more_than_they_may_see(
    api: Api, owner_token: str, organisation: str
) -> None:
    technician = api.join(owner_token, organisation, "tom@example.com", "technician")
    # It isn't told that there is such a thing, and wouldn't get it if it guessed.
    ask(api, organisation, technician, [("listRevenue", {"year": 2026})], "No idea.")
    assert "listRevenue" not in api.ai.tools
    assert read(api)[0]["failed"]
    ask(api, organisation, owner_token, [("listRevenue", {"year": 2026})], "Nothing.")
    assert "listRevenue" in api.ai.tools
    assert not read(api)[0]["failed"]


def test_only_the_person_sees_a_conversation(api: Api, owner_token: str, organisation: str) -> None:
    viewer = api.join(owner_token, organisation, "vera@example.com", "viewer")
    done = ask(api, organisation, viewer, "Fine.")[-1]
    path = f"/organisations/{organisation}/conversations"
    assert api.call("GET", path, token=owner_token) == (200, [])
    one = f"{path}/{done['conversation_id']}"
    assert api.call("GET", one, token=owner_token)[0] == 404
    assert api.call("DELETE", one, token=owner_token)[0] == 404
    body = {"question": "And?", "conversation_id": done["conversation_id"]}
    status, _ = api.call("POST", f"/organisations/{organisation}/questions", body, owner_token)
    assert status == 404
    assert api.call("DELETE", one, token=viewer)[0] == 204
    assert api.call("GET", one, token=viewer)[0] == 404


def test_other_permissions_need_a_new_conversation(
    api: Api, owner_token: str, organisation: str
) -> None:
    viewer = api.join(owner_token, organisation, "vera@example.com", "viewer")
    done = ask(api, organisation, viewer, "Fine.")[-1]
    _, members = api.call("GET", f"/organisations/{organisation}/members", token=owner_token)
    user = next(one["user_id"] for one in members if one["role"] == "viewer")
    path = f"/organisations/{organisation}/members/{user}"
    assert api.call("PATCH", path, {"role": "technician"}, owner_token)[0] == 204
    body = {"question": "And?", "conversation_id": done["conversation_id"]}
    status, answer = api.call("POST", f"/organisations/{organisation}/questions", body, viewer)
    assert (status, answer["code"]) == (409, "conversation_is_over")
    story = f"/organisations/{organisation}/conversations/{done['conversation_id']}"
    assert not api.call("GET", story, token=viewer)[1]["goes_on"]


def test_off_until_somebody_turns_it_on(api: Api, owner_token: str) -> None:
    organisation = api.organisation(owner_token)
    path = f"/organisations/{organisation}"
    assert api.call("GET", f"{path}/assistant", token=owner_token)[1] == {
        "set_up": True,
        "on": False,
        "provider": "Nobody",
        "model": "scripted",
    }
    question = {"question": "How are we doing?"}
    status, answer = api.call("POST", f"{path}/questions", question, owner_token)
    assert (status, answer["code"]) == (409, "assistant_is_off")
    operator = api.join(owner_token, organisation, "olga@example.com", "operator")
    turn(api, organisation, operator, on=True, want=403)
    turn(api, organisation, owner_token, on=True)
    ask(api, organisation, operator, "Fine.")

    api.without_ai()
    status, answer = api.call("POST", f"{path}/questions", question, owner_token)
    assert (status, answer["code"]) == (409, "no_assistant")
    assert not api.call("GET", f"{path}/assistant", token=owner_token)[1]["set_up"]
    turn(api, organisation, owner_token, on=False)
    turn(api, organisation, owner_token, on=True, want=409)
    _, log = api.call("GET", f"{path}/audit-log", token=owner_token)
    actions = [entry["action"] for entry in log if entry["action"].startswith("assistant.")]
    assert actions == ["assistant.turned_off", "assistant.turned_on"]


def test_so_many_questions_a_day(api: Api, owner_token: str, organisation: str) -> None:
    for _ in range(5):
        ask(api, organisation, owner_token, "Fine.")
    path = f"/organisations/{organisation}/questions"
    assert api.call("POST", path, {"question": "And now?"}, owner_token)[0] == 429


def test_cards_and_people_are_kept_back(api: Api, owner_token: str, organisation: str) -> None:
    path = f"/organisations/{organisation}"
    site = api.post(f"{path}/sites", 201, owner_token, name="Hafen", address="Kiel")
    api.post(f"{path}/cards", 201, owner_token, number="04A1B2C3", label="Mira's Hafen card")
    ticket = {"title": "Hafen: cable", "site_id": site["id"], "kind": "repair"}
    api.post(f"{path}/tickets", 201, owner_token, **ticket)
    ask(api, organisation, owner_token, [("search", {"q": "hafen"}), ("listTickets", {})], "Two.")
    found, tickets = read(api)
    assert {one["kind"] for one in json.loads(found["content"])} == {"site", "ticket"}
    assert "Mira" not in found["content"] + tickets["content"]
    assert "assignee" not in json.loads(tickets["content"])[0]


def test_long_lists_are_cut(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lookups, "MOST", 200)
    worked, cut = lookups._shortened(list(range(1000)))
    assert worked
    assert len(json.dumps(cut)) <= 250
    assert len(cut["first"]) + cut["left_out"] == 1000
    assert lookups._shortened({"days": list(range(1000))})[0] is False


def test_times_are_those_of_the_market() -> None:
    winter, summer = "2026-12-24T23:30:05.123456Z", "2026-07-01T10:00:00+00:00"
    assert lookups.by_our_clock(json.dumps([winter, summer, "2026-07-01"])) == json.dumps(
        ["2026-12-25T00:30:05+01:00", "2026-07-01T12:00:00+02:00", "2026-07-01"]
    )
    # A model took the time in a station's message for the time of day.
    said = '[2,"7","StatusNotification",{"status":"Faulted","timestamp":"2026-12-25T18:59:20Z"}]'
    assert lookups.by_our_clock(said) == said.replace("18:59:20Z", "19:59:20+01:00")
    for nonsense in ("2026-13-45T99:00:00Z", "0001-01-01T00:00:00+14:00"):
        assert lookups.by_our_clock(f"at {nonsense}") == f"at {nonsense}"


def test_a_model_gets_kilowatt_hours(api: Api) -> None:
    # One wrote "3,624,651.7 kWh" for a site that had used 3,624.7.
    found = {"sites": [{"energy_wh": 3624651.7, "returned_wh": 0.0, "power_w": None, "kwh": 5}]}
    assert lookups._public(found) == {
        "sites": [{"energy_kwh": 3624.652, "returned_kwh": 0.0, "power_kw": None, "kwh": 5}]
    }
    described = " ".join(one.tool.description for one in lookups._read(api.contract()).values())
    assert "energy_kwh" in described
    assert not re.search(r"_wh?\b", described)


def test_every_lookup_only_reads_and_explains_itself(api: Api) -> None:
    contract = api.contract()
    reads = {m["get"]["operationId"] for m in contract["paths"].values() if "get" in m}
    assert lookups.OFFERED.keys() <= reads
    tools = lookups._read(contract)
    assert tools.keys() == lookups.OFFERED.keys()
    for operation in tools.values():
        shown = json.dumps(operation.tool.schema)
        assert "organisation_id" not in shown
        assert "$ref" not in shown


def test_old_conversations_go(api: Api, owner: Engine, owner_token: str, organisation: str) -> None:
    kept = ask(api, organisation, owner_token, "Fine.")[-1]["conversation_id"]
    old = ask(api, organisation, owner_token, "Fine.")[-1]["conversation_id"]
    with owner.begin() as db:
        older = "UPDATE conversations SET changed_at = now() - interval '91 days' WHERE id = :id"
        db.execute(text(older), {"id": old})
        db.execute(text("SELECT delete_old_conversations()"))
        assert [str(one) for one in db.scalars(text("SELECT id FROM conversations"))] == [kept]
        assert db.scalar(text("SELECT count(*) FROM questions")) == 1
