"""Work at the stations: who does what, and what has happened to it."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine

from .conftest import Api
from .test_alarms import Network


@pytest.fixture
def network(api: Api, owner: Engine) -> Network:
    token = api.account("mira@example.com")
    network = Network(api, owner, token, f"/organisations/{api.organisation(token)}")
    network.station("One")
    return network


def add(network: Network, want: int = 201, **body: Any) -> Any:
    if not body.keys() & {"site_id", "station_id", "alarm_id"}:
        body["station_id"] = network.stations["One"]
    body.setdefault("title", "Broken plug")
    return network.api.post(f"{network.base}/tickets", want, network.token, **body)


def change(network: Network, ticket: Any, token: str = "", want: int = 200, **body: Any) -> Any:
    path = f"{network.base}/tickets/{ticket['id']}"
    status, answer = network.api.call("PATCH", path, body, token or network.token)
    assert status == want, answer
    return answer


def titles(network: Network, query: str = "", token: str = "") -> list[str]:
    path = f"{network.base}/tickets{query}"
    status, found = network.api.call("GET", path, token=token or network.token)
    assert status == 200, found
    return [ticket["title"] for ticket in found]


def user(network: Network, token: str) -> str:
    me: str = network.api.call("GET", "/me", token=token)[1]["id"]
    return me


def test_the_story_of_a_ticket(network: Network) -> None:
    api = network.api
    noah = api.join(network.token, network.base.split("/")[-1], "noah@example.com", "operator")
    made = add(network, title=" Broken plug ", description="The left one", due_on="2027-01-09")
    assert (made["number"], made["title"], made["state"]) == (1, "Broken plug", "open")
    assert (made["site"], made["station"], made["assignee"]) == ("Harbour", "One", None)
    assert (made["kind"], made["priority"], made["alarm"]) == ("repair", "normal", None)
    assert [(e["note"], e["changes"]) for e in made["entries"]] == [(None, {})]

    changed = change(network, made, assigned_to=user(network, noah), priority="high", note="Hurry")
    assert changed["assignee"] == changed["entries"][1]["changes"]["assigned_to"][1]
    assert changed["entries"][1]["note"] == "Hurry"
    assert changed["entries"][1]["changes"]["priority"] == ["normal", "high"]
    # Nothing new is no entry.
    assert change(network, made, priority="high", title=None) == changed

    done = change(network, made, noah, state="done", due_on=None)
    assert done["done_at"]
    assert done["entries"][2]["changes"] == {
        "state": ["open", "done"],
        "due_on": ["2027-01-09", None],
    }
    assert done["description"] == "The left one"
    again = change(network, made, state="in_progress")
    assert again["done_at"] is None
    path = f"{network.base}/tickets/{made['id']}"
    assert api.call("GET", path, token=network.token) == (200, again)


def test_the_most_urgent_first(network: Network) -> None:
    site = network.sites["Harbour"]
    add(network, title="Paint", priority="low")
    add(network, title="Later", due_on="2027-02-01")
    add(network, title="Some time")
    add(network, title="Sooner", due_on="2027-01-01", site_id=site)
    urgent = add(network, title="Fire", priority="urgent", assigned_to=user(network, network.token))
    assert titles(network) == ["Fire", "Sooner", "Later", "Some time", "Paint"]
    assert titles(network, "?skip=1&limit=2") == ["Sooner", "Later"]
    assert titles(network, "?mine=true") == ["Fire"]
    assert "Sooner" not in titles(network, f"?station_id={network.stations['One']}")
    assert len(titles(network, f"?site_id={site}")) == 5
    change(network, urgent, state="done")
    assert (titles(network, "?done=true"), len(titles(network))) == (["Fire"], 4)


def test_an_alarm_gets_one_ticket_and_is_taken(network: Network) -> None:
    network.offline("One", 11)
    network.look()
    [alarm] = network.alarms()
    assert (alarm["ticket_id"], alarm["ticket_number"]) == (None, None)
    ticket = add(network, title="Look at the router", alarm_id=alarm["id"])
    assert ticket["station"] == "One"
    assert ticket["alarm"]["kind"] == "offline"
    assert ticket["alarm"]["closed_at"] is None
    [alarm] = network.alarms()
    assert (alarm["ticket_id"], alarm["ticket_number"]) == (ticket["id"], 1)
    assert alarm["taken_at"]
    assert add(network, 409, alarm_id=alarm["id"])["code"] == "ticket_known"

    # The work isn't done just because the alarm is over.
    network.online("One")
    assert network.open() == []
    path = f"{network.base}/tickets/{ticket['id']}"
    now = network.api.call("GET", path, token=network.token)[1]
    assert (now["state"], bool(now["alarm"]["closed_at"])) == ("open", True)


def test_who_may_do_what(network: Network) -> None:
    api = network.api
    organisation = network.base.split("/")[-1]
    viewer = api.join(network.token, organisation, "vera@example.com", "viewer")
    ticket = add(network)
    assert titles(network, token=viewer) == ["Broken plug"]
    change(network, ticket, viewer, 403, note="Me too")
    api.post(f"{network.base}/tickets", 403, viewer, title="x", site_id=network.sites["Harbour"])
    # Nobody gives work to someone who may not do it, or who isn't there.
    change(network, ticket, want=404, assigned_to=user(network, viewer))
    add(network, 404, assigned_to=str(uuid4()))
    stranger = api.account("stranger@example.com")
    change(network, ticket, stranger, 404, note="Hello")

    for wrong in ({"title": " "}, {"kind": "party"}, {"site_id": network.sites["Harbour"]}):
        add(network, 422, station_id=network.stations["One"], **wrong)
    add(network, 404, station_id=str(uuid4()))
    add(network, 404, site_id=str(uuid4()))
    add(network, 404, alarm_id=str(uuid4()))


def test_what_is_left_when_things_go(network: Network) -> None:
    api = network.api
    organisation = network.base.split("/")[-1]
    noah = api.join(network.token, organisation, "noah@example.com", "operator")
    network.offline("One", 11)
    network.look()
    [alarm] = network.alarms()
    ticket = add(network, alarm_id=alarm["id"], assigned_to=user(network, noah))
    member = f"{network.base}/members/{user(network, noah)}"
    assert api.call("DELETE", member, token=network.token)[0] == 204
    station = f"{network.base}/stations/{network.stations['One']}"
    assert api.call("DELETE", station, token=network.token)[0] == 204
    path = f"{network.base}/tickets/{ticket['id']}"
    left = api.call("GET", path, token=network.token)[1]
    assert (left["assignee"], left["station"], left["alarm"]) == (None, None, None)
    assert left["site"] == "Harbour"
    assert api.call("DELETE", f"{network.base}/sites/{left['site_id']}", token=network.token)[0]
    assert titles(network) == []


def test_two_at_once_get_two_numbers(network: Network) -> None:
    with ThreadPoolExecutor(8) as people:
        made = list(people.map(lambda _: add(network)["number"], range(16)))
    assert sorted(made) == list(range(1, 17))
