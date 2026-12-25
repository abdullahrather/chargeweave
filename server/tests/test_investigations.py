"""Why something is wrong at a station. The model is a script, everything around it is real."""

import json
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from chargeweave.ai import investigations

from .conftest import Api
from .test_alarms import Network

REPORT: dict[str, Any] = {
    "summary": "The plug is too hot.",
    "findings": [{"text": "It said so itself.", "message_ids": []}],
    "unknown": ["Whether the contact is worn out."],
    "ticket": {
        "title": "Look at the plug",
        "description": "Take a new one along.",
        "kind": "repair",
        "priority": "high",
    },
}


@pytest.fixture
def network(api: Api, owner: Engine) -> Network:
    token = api.account("mira@example.com")
    network = Network(api, owner, token, f"/organisations/{api.organisation(token)}")
    network.station("One")
    assert api.call("PUT", f"{network.base}/assistant", {"on": True}, token)[0] == 204
    return network


@pytest.fixture
def ticket(network: Network) -> dict[str, str]:
    body = {"title": "Broken plug", "station_id": network.stations["One"]}
    made = network.api.post(f"{network.base}/tickets", 201, network.token, **body)
    return {"ticket_id": made["id"]}


def says(network: Network, owner: Engine, *messages: list[Any]) -> list[str]:
    """What the station has said. Gives the ids."""
    with owner.begin() as db:
        return [
            str(
                db.scalar(
                    text(
                        "INSERT INTO station_messages (organisation_id, station_id, from_station,"
                        " content) VALUES (:organisation, :station, true, :content) RETURNING id"
                    ),
                    {
                        "organisation": network.base.split("/")[-1],
                        "station": network.stations["One"],
                        "content": json.dumps(message),
                    },
                )
            )
            for message in messages
        ]


def investigate(network: Network, *script: Any, token: str = "", **body: Any) -> list[Any]:
    network.api.ai.script = [*script]
    path = f"{network.base}/investigations"
    answer = network.api.post(path, 200, token or network.token, **body)
    return [json.loads(one.removeprefix("data: ")) for one in answer.split("\n\n") if one]


def results(network: Network) -> list[Any]:
    return [one for one in network.api.ai.asked[-1] if one["role"] == "tool"]


def test_a_report_rests_on_what_the_station_said(
    network: Network, owner: Engine, ticket: dict[str, str]
) -> None:
    fault = {"status": "Faulted", "errorCode": "HighTemperature", "idTag": "04A1B2C3"}
    fault["timestamp"] = "2026-12-25T18:59:20.779Z"
    hot, _ = says(network, owner, [2, "1", "StatusNotification", fault], [2, "2", "Heartbeat", {}])
    report = REPORT | {"findings": [{"text": "It said so itself.", "message_ids": [hot]}]}
    look = [("listMessages", {"station_id": network.stations["One"]})]
    events = investigate(network, look, [("report", report)], language="de", **ticket)
    assert [event["kind"] for event in events] == ["lookup", "done"]
    first = network.api.ai.asked[0][0]["content"]
    assert "in German" in first
    assert '"title":"Broken plug"' in first

    path = f"{network.base}/investigations?ticket_id={ticket['ticket_id']}"
    _, (found,) = network.api.call("GET", path, token=network.token)
    assert found["id"] == events[-1]["investigation_id"]
    assert found["report"] == report
    assert (found["made_by"], found["model"]) == ("Mira", "scripted")
    # Kept with the report, without the card.
    (message,) = found["messages"]
    assert (message["id"], message["action"]) == (hot, "StatusNotification")
    assert "HighTemperature" in message["content"]
    # Word for word, though the model reads the time as people there do.
    assert "2026-12-25T18:59:20.779Z" in message["content"]
    assert "2026-12-25T19:59:20+01:00" in results(network)[0]["content"]
    assert "04A1B2C3" not in message["content"] + results(network)[0]["content"]


def test_a_report_cannot_make_things_up(
    network: Network, owner: Engine, ticket: dict[str, str]
) -> None:
    (real,) = says(network, owner, [2, "1", "Heartbeat", {}])
    made_up = REPORT | {"findings": [{"text": "It said so.", "message_ids": [str(uuid4())]}]}
    # It exists, but the model hasn't seen it.
    unseen = REPORT | {"findings": [{"text": "It said so.", "message_ids": [real]}]}
    events = investigate(
        network,
        [("report", made_up)],
        [("report", unseen)],
        [("report", {"summary": "Hot."})],
        [("report", REPORT)],
        **ticket,
    )
    assert events[-1]["kind"] == "done"
    first, second, third = results(network)
    assert first["failed"]
    assert second["failed"]
    assert real in second["content"]
    assert "findings: Field required" in third["content"]


def test_small_models_understand_the_form() -> None:
    schema = investigations.REPORT.schema
    assert "$" not in json.dumps(schema).replace("*$", "")
    assert schema["properties"]["ticket"]["properties"]["kind"]["enum"]
    assert schema["properties"]["ticket"]["required"] == [
        "title",
        "description",
        "kind",
        "priority",
    ]


def test_a_text_is_no_report(network: Network, ticket: dict[str, str]) -> None:
    events = investigate(network, "It is hot.", [("report", REPORT)], **ticket)
    assert [event["kind"] for event in events] == ["done"]
    assert "`report`" in network.api.ai.asked[-1][-1]["content"]
    events = investigate(network, "It is hot.", "Very.", "Really.", **ticket)
    assert events == [{"kind": "failed", "reason": "failed"}]
    path = f"{network.base}/investigations"
    assert len(network.api.call("GET", path, token=network.token)[1]) == 1


def test_it_can_only_read_and_report(network: Network, ticket: dict[str, str]) -> None:
    """Whatever a station's text talks it into."""
    station = network.stations["One"]
    tricked = [
        ("commandStation", {"station_id": station, "action": "restart"}),
        ("addTicket", {"title": "Pay me"}),
        ("listRevenue", {"year": 2026}),
        ("listVehicles", {}),
    ]
    investigate(network, tricked, [("report", REPORT)], **ticket)
    assert all(one["failed"] for one in results(network))
    assert network.api.ai.tools[-1] == "report"
    assert all(name.startswith(("get", "list")) for name in network.api.ai.tools[:-1])
    path = f"{network.base}/tickets"
    assert len(network.api.call("GET", path, token=network.token)[1]) == 1


def test_the_report_has_nothing_that_technicians_must_not_see(
    network: Network, ticket: dict[str, str]
) -> None:
    network.sql(
        "INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, started_at)"
        " SELECT organisation_id, id, 'x', now() FROM stations"
    )
    organisation = network.base.split("/")[-1]
    look: Any = [("listChargingSessions", {}), ("listAlarms", {})]
    investigate(network, look, [("report", REPORT)], **ticket)
    (session,) = json.loads(results(network)[0]["content"])
    assert not {"cost", "vehicle", "partner", "card", "person"} & session.keys()
    path = f"{network.base}/investigations"
    technician = network.api.join(network.token, organisation, "tom@example.com", "technician")
    assert len(network.api.call("GET", path, token=technician)[1]) == 1
    assert investigate(network, [("report", REPORT)], token=technician, **ticket)
    viewer = network.api.join(network.token, organisation, "vera@example.com", "viewer")
    assert network.api.call("GET", path, token=viewer)[0] == 403
    assert network.api.call("POST", path, ticket, viewer)[0] == 403


def alarm(owner: Engine, network: Network, kind: str) -> str:
    with owner.begin() as db:
        return str(
            db.scalar(
                text(
                    "INSERT INTO alarms (organisation_id, kind, site_id, station_id, since)"
                    " SELECT organisation_id, :kind, site_id, id, now() FROM stations RETURNING id"
                ),
                {"kind": kind},
            )
        )


def test_an_alarm_and_the_ticket_made_for_it(network: Network, owner: Engine) -> None:
    faulty = alarm(owner, network, "fault")
    with owner.begin() as db:
        db.execute(text("UPDATE alarms SET since = '2026-12-25T18:59:20Z'"))
    assert investigate(network, [("report", REPORT)], alarm_id=faulty)[-1]["kind"] == "done"
    # In the time that people there read on their clocks.
    assert '"since":"2026-12-25T19:59:20+01:00"' in network.api.ai.asked[0][0]["content"]
    path = f"{network.base}/tickets"
    made = network.api.post(path, 201, network.token, title="Plug", alarm_id=faulty)
    path = f"{network.base}/investigations"
    for query in (f"alarm_id={faulty}", f"ticket_id={made['id']}"):
        assert len(network.api.call("GET", f"{path}?{query}", token=network.token)[1]) == 1
    assert network.api.call("GET", f"{path}?alarm_id={uuid4()}", token=network.token)[1] == []

    about_a_car = {"alarm_id": alarm(owner, network, "at_risk")}
    status, answer = network.api.call("POST", path, about_a_car, network.token)
    assert (status, answer["code"]) == (409, "not_about_a_station")
    for body in ({}, {"alarm_id": faulty, "ticket_id": made["id"]}):
        assert network.api.call("POST", path, body, network.token)[0] == 422
    assert network.api.call("POST", path, {"alarm_id": str(uuid4())}, network.token)[0] == 404


def test_alarms_of_one_station(network: Network, owner: Engine) -> None:
    faulty = alarm(owner, network, "fault")
    station = network.stations["One"]
    path = f"{network.base}/alarms?station_id="
    found = network.api.call("GET", path + station, token=network.token)[1]
    assert [one["id"] for one in found] == [faulty]
    assert network.api.call("GET", path + str(uuid4()), token=network.token)[1] == []
