"""Checklists: what has to be checked, and what was found on each ticket."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from sqlalchemy import Engine

from .conftest import Api
from .test_alarms import Network
from .test_tickets import add, change

STEPS = [
    {"text": "Housing and cable undamaged", "answer": "check"},
    {"text": "Insulation resistance", "answer": "number", "unit": "MΩ"},
    {"text": "Anything else", "answer": "text", "required": False},
]


@pytest.fixture
def network(api: Api, owner: Engine) -> Network:
    token = api.account("mira@example.com")
    network = Network(api, owner, token, f"/organisations/{api.organisation(token)}")
    network.station("One")
    return network


def call(network: Network, method: str, path: str, body: Any = None, want: int = 200) -> Any:
    status, answer = network.api.call(method, f"{network.base}{path}", body, network.token)
    assert status == want, answer
    return answer


def checklist(network: Network, name: str = "Yearly check", steps: Any = STEPS) -> Any:
    return call(network, "POST", "/checklists", {"name": name, "steps": steps}, 201)


def answer(network: Network, ticket: Any, step: int, value: Any, want: int = 200) -> Any:
    step_id = ticket["checklists"][0]["steps"][step]["id"]
    path = f"/tickets/{ticket['id']}/steps/{step_id}"
    return call(network, "PUT", path, {"value": value}, want)


def test_a_ticket_is_done_once_all_that_is_required_has_an_answer(network: Network) -> None:
    ticket = add(network, checklist_id=checklist(network)["id"])
    [copy] = ticket["checklists"]
    assert copy["name"] == "Yearly check"
    assert [(s["text"], s["unit"], s["required"], s["value"]) for s in copy["steps"]] == [
        ("Housing and cable undamaged", None, True, None),
        ("Insulation resistance", "MΩ", True, None),
        ("Anything else", None, False, None),
    ]
    first = answer(network, ticket, 0, False)["checklists"][0]["steps"][0]
    assert first["value"] is False
    assert first["answered_by"]
    refused = change(network, ticket, want=409, state="done", note="Finished")
    assert refused["code"] == "steps_missing"
    assert len(call(network, "GET", f"/tickets/{ticket['id']}")["entries"]) == 1
    seen = answer(network, ticket, 1, 230)
    assert seen["checklists"][0]["steps"][1]["value"] == 230
    assert seen["changed_at"] > ticket["changed_at"]
    assert change(network, ticket, state="done")["state"] == "done"

    # Then it stays as it is, unless the ticket is opened again.
    assert answer(network, ticket, 0, True, 409)["code"] == "ticket_done"
    path = f"/tickets/{ticket['id']}/checklists"
    other = {"checklist_id": checklist(network, "Another one")["id"]}
    assert call(network, "POST", path, other, 409)["code"] == "ticket_done"
    assert call(network, "DELETE", f"{path}/{copy['id']}", want=409)["code"] == "ticket_done"
    change(network, ticket, state="open")
    assert answer(network, ticket, 0, True)["checklists"][0]["steps"][0]["value"] is True


def test_the_same_answer_twice_counts_once(network: Network) -> None:
    ticket = add(network, checklist_id=checklist(network)["id"])
    once = answer(network, ticket, 2, "  Rust on the door ")
    assert once["checklists"][0]["steps"][2]["value"] == "Rust on the door"
    assert answer(network, ticket, 2, "Rust on the door") == once
    gone = answer(network, ticket, 2, None)["checklists"][0]["steps"][2]
    assert (gone["value"], gone["answered_at"], gone["answered_by"]) == (None, None, None)


@pytest.mark.parametrize(
    ("step", "value"),
    [(0, "yes"), (0, 1), (1, True), (1, "12"), (2, 5), (2, True), (2, "  "), (2, "x" * 2001)],
)
def test_answers_have_to_fit_the_question(network: Network, step: int, value: Any) -> None:
    ticket = add(network, checklist_id=checklist(network)["id"])
    answer(network, ticket, step, value, 422)


def test_tickets_keep_the_checklist_they_got(network: Network) -> None:
    made = checklist(network)
    ticket = add(network, checklist_id=made["id"])
    new = {"name": "Short check", "steps": [{"text": "Look at it"}]}
    changed = call(network, "PUT", f"/checklists/{made['id']}", new)
    assert changed["steps"] == [
        {"text": "Look at it", "answer": "check", "unit": None, "required": True}
    ]
    path = f"/tickets/{ticket['id']}"
    assert call(network, "GET", path)["checklists"] == ticket["checklists"]
    # It has another name now, so the ticket can get it too.
    both = call(network, "POST", f"{path}/checklists", {"checklist_id": made["id"]}, 201)
    assert [copy["name"] for copy in both["checklists"]] == ["Yearly check", "Short check"]
    again = call(network, "POST", f"{path}/checklists", {"checklist_id": made["id"]}, 409)
    assert again["code"] == "checklist_used"
    call(network, "DELETE", f"/checklists/{made['id']}", want=204)
    assert call(network, "GET", "/checklists") == []
    assert call(network, "GET", path)["checklists"] == both["checklists"]
    actions = [entry["action"] for entry in call(network, "GET", "/audit-log")]
    assert [a for a in actions if a.startswith("checklist")] == [
        "checklist.deleted",
        "checklist.changed",
        "checklist.added",
    ]


def test_a_checklist_can_be_taken_off_until_somebody_begins(network: Network) -> None:
    ticket = add(network, checklist_id=checklist(network)["id"])
    path = f"/tickets/{ticket['id']}/checklists/{ticket['checklists'][0]['id']}"
    answer(network, ticket, 0, True)
    assert call(network, "DELETE", path, want=409)["code"] == "checklist_begun"
    answer(network, ticket, 0, None)
    without = call(network, "DELETE", path)
    assert without["checklists"] == []
    assert without["entries"][-1]["changes"] == {"checklist": ["Yearly check", None]}
    call(network, "DELETE", path, want=404)
    assert change(network, ticket, state="done")["state"] == "done"


def test_a_step_is_reached_only_through_its_own_ticket(network: Network) -> None:
    ticket = add(network, checklist_id=checklist(network)["id"])
    other = add(network, title="Another one")
    step = ticket["checklists"][0]["steps"][0]["id"]
    call(network, "PUT", f"/tickets/{other['id']}/steps/{step}", {"value": True}, 404)
    copy = ticket["checklists"][0]["id"]
    call(network, "DELETE", f"/tickets/{other['id']}/checklists/{copy}", want=404)


@pytest.mark.parametrize(
    "steps",
    [
        [],
        [{"text": " "}],
        [{"text": "x", "answer": "colour"}],
        [{"text": "x", "answer": "check", "unit": "V"}],
        [{"text": "x"}] * 101,
    ],
)
def test_checklists_that_make_no_sense(network: Network, steps: Any) -> None:
    call(network, "POST", "/checklists", {"name": "x", "steps": steps}, 422)


def test_two_checklists_have_two_names(network: Network) -> None:
    checklist(network)
    other = checklist(network, "Another one")
    body = {"name": "Yearly check", "steps": STEPS}
    assert call(network, "POST", "/checklists", body, 409)["code"] == "checklist_known"
    call(network, "PUT", f"/checklists/{other['id']}", body, 409)


def test_nobody_is_done_while_an_answer_is_taken_back(network: Network) -> None:
    ticket = add(network, checklist_id=checklist(network, steps=[{"text": "Look"}])["id"])
    step = (
        f"{network.base}/tickets/{ticket['id']}/steps/{ticket['checklists'][0]['steps'][0]['id']}"
    )
    for _ in range(5):
        answer(network, ticket, 0, True)
        with ThreadPoolExecutor(2) as pool:
            done = pool.submit(
                network.api.call,
                "PATCH",
                f"{network.base}/tickets/{ticket['id']}",
                {"state": "done"},
                network.token,
            )
            back = pool.submit(network.api.call, "PUT", step, {"value": None}, network.token)
        assert sorted([done.result()[0], back.result()[0]]) == [200, 409]
        change(network, ticket, state="open")
