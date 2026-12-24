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


def test_a_technician_gets_a_ticket_by_email(network: Network) -> None:
    api = network.api
    organisation = network.base.split("/")[-1]
    tilda = api.join(network.token, organisation, "tilda@example.com", "technician")
    ticket = add(network, assigned_to=user(network, tilda))
    api.call("GET", "/healthz")  # by now the email is out
    [mail] = [mail for mail in api.outbox.sent if "/tickets/" in mail.body]
    assert (mail.to, mail.subject) == ("tilda@example.com", "Ticket #1: Broken plug")
    assert f"/en/organisations/{organisation}/tickets/{ticket['id']}" in mail.body

    # Not again for other changes, and not for what they do themselves.
    change(network, ticket, priority="high")
    change(network, ticket, tilda, assigned_to=None)
    change(network, ticket, tilda, assigned_to=user(network, tilda), state="in_progress")
    assert len([mail for mail in api.outbox.sent if "/tickets/" in mail.body]) == 1


def test_searching_for_tickets(network: Network) -> None:
    api = network.api
    api.post(f"{network.base}/vehicles", 201, network.token, name="Broken van")
    api.post(f"{network.base}/cards", 201, network.token, number="04A1", label="Broken card")
    add(network)
    add(network, title="Paint", site_id=network.sites["Harbour"])
    organisation = network.base.split("/")[-1]

    def found(words: str, token: str = network.token) -> list[tuple[str, str]]:
        path = f"{network.base}/search?q={words}"
        return [(hit["kind"], hit["about"]) for hit in api.call("GET", path, token=token)[1]]

    assert found("%232") == [("ticket", "#2 · Harbour")]
    everything = [("ticket", "#1 · One, Harbour"), ("vehicle", ""), ("card", "04A1")]
    assert found("broken") == everything
    viewer = api.join(network.token, organisation, "vera@example.com", "viewer")
    technician = api.join(network.token, organisation, "tilda@example.com", "technician")
    assert found("broken", viewer) == everything[:2]
    assert found("broken", technician) == everything[:1]


def test_a_technician_sees_no_costs(network: Network) -> None:
    api = network.api
    organisation = network.base.split("/")[-1]
    prices = {"currency": "EUR", "tax_percent": 19, "parts": [{"kind": "energy", "price": 0.49}]}
    made = api.post(f"{network.base}/price-lists", 201, network.token, name="x", prices=prices)
    network.sql(
        "INSERT INTO charging_sessions"
        " (organisation_id, station_id, transaction_id, started_at, ended_at, card_number)"
        " SELECT organisation_id, id, '1', now(), now(), '04A1' FROM stations"
    )
    network.sql(
        "INSERT INTO session_costs"
        " (organisation_id, session_id, price_version_id, currency, total, tax, lines)"
        " SELECT organisation_id, id, :version, 'EUR', 100, 16, '[]' FROM charging_sessions",
        version=made["versions"][0]["id"],
    )
    tilda = api.join(network.token, organisation, "tilda@example.com", "technician")
    path = f"{network.base}/charging-sessions"
    [seen] = api.call("GET", path, token=network.token)[1]
    [seen_by_tilda] = api.call("GET", path, token=tilda)[1]
    assert (seen["cost"], seen_by_tilda["cost"]) == ({"currency": "EUR", "amount": 100}, None)
    assert (seen["card_number"], seen_by_tilda["card_number"]) == ("04A1", None)
    van = api.post(f"{network.base}/vehicles", 201, network.token, name="Van 1")["id"]
    known = {"number": "04A1", "label": "Van key", "vehicle_id": van}
    api.post(f"{network.base}/cards", 201, network.token, **known)
    assert api.call("GET", path, token=network.token)[1][0]["card"] == "Van key"
    assert api.call("GET", path, token=tilda)[1][0]["card"] is None


def test_a_technician_sees_no_prices_of_a_site(network: Network) -> None:
    api = network.api
    organisation = network.base.split("/")[-1]
    network.sql("UPDATE sites SET on_top = 18.5, fed_in = 7, guest_reserve = 50")
    tilda = api.join(network.token, organisation, "tilda@example.com", "technician")
    [site] = api.call("GET", f"{network.base}/sites", token=network.token)[1]
    path = f"{network.base}/sites/{site['id']}"
    for token, shown in [
        (network.token, ({"on_top": 18.5, "fed_in": 7.0}, 50)),
        (tilda, (None, None)),
    ]:
        for seen in (
            api.call("GET", f"{network.base}/sites", token=token)[1][0],
            api.call("GET", path, token=token)[1],
        ):
            assert (seen["name"], seen["tariff"], seen["guest_reserve"]) == (site["name"], *shown)


def test_a_change_sent_again_happens_once(network: Network) -> None:
    ticket, sent = add(network), str(uuid4())
    with ThreadPoolExecutor(4) as pool:
        answers = list(
            pool.map(
                lambda _: change(network, ticket, id=sent, note="Dried", state="waiting"), range(4)
            )
        )
    assert all(answer == answers[0] for answer in answers)
    assert [entry["note"] for entry in answers[0]["entries"]] == [None, "Dried"]
    # Somebody went on meanwhile. The old change, sent once more, doesn't undo that.
    change(network, ticket, state="done")
    assert change(network, ticket, id=sent, note="Dried", state="waiting")["state"] == "done"
    # Neither does one that changed nothing the first time. It isn't part of the story.
    idle = str(uuid4())
    entries = change(network, ticket, id=idle, state="done")["entries"]
    assert len(entries) == 3
    change(network, ticket, state="open")
    again = change(network, ticket, id=idle, state="done")
    assert (again["state"], len(again["entries"])) == ("open", 4)
    # Another ticket has nothing to do with it.
    other = add(network, title="Another one")
    assert len(change(network, other, id=sent, note="Dried")["entries"]) == 2
