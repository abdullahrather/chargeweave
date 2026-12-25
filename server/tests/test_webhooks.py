"""An organisation's own programs are told what happens."""

import base64
import hashlib
import hmac
import json
import time
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import Engine, text

from chargeweave import background, deliveries, webhooks
from chargeweave.deliveries import Sender, Undelivered, signed
from chargeweave.webhooks import WebhookMessage, WebhookTest

from .conftest import Api

MIRA = "mira@example.com"
URL = "https://erp.example/hook?for=us"


class Receiver:
    """The programs of others, and the job that tells them."""

    def __init__(self, api: Api) -> None:
        self.api = api
        self.answer: int | Undelivered = 200
        self.got: list[tuple[str, dict[str, Any], Mapping[str, str], bytes]] = []
        self.sender = Sender(api._app.state.sessions, api._app.state.vault, self.post)

    async def post(self, url: str, content: bytes, headers: Mapping[str, str]) -> int:
        message = json.loads(content)
        # What the API's description says about it.
        described = WebhookTest if message["type"] == "webhook.test" else WebhookMessage
        read = described.model_validate(message)
        assert read.model_dump(mode="json", exclude_none=True)["data"] == message["data"]
        self.got.append((url, message, headers, content))
        if isinstance(self.answer, Undelivered):
            raise self.answer
        return self.answer

    def told(self) -> list[dict[str, Any]]:
        """The messages of the next turn."""
        self.got = []

        async def turn() -> None:
            for task in await self.sender.go_on():
                await task

        portal = self.api._client.portal
        assert portal
        portal.call(turn)
        return [message for _, message, *_ in self.got]


@pytest.fixture
def mira(api: Api) -> str:
    return api.account(MIRA)


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira)}"


@pytest.fixture
def receiver(api: Api) -> Receiver:
    return Receiver(api)


def add(api: Api, token: str, base: str, *events: str, url: str = URL) -> dict[str, Any]:
    made: dict[str, Any] = api.post(f"{base}/webhooks", 201, token, url=url, events=events)
    return made


def do(owner: Engine, statement: str, **values: Any) -> None:
    with owner.begin() as db:
        db.execute(text(statement), values)


def test_the_signature_of_the_standard() -> None:
    # The example of https://github.com/standard-webhooks/standard-webhooks
    signature = signed(
        "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw",
        "msg_p5jXN8AQM9LWM0D4loKWxJek",
        1614265330,
        b'{"test": 2432232314}',
    )["webhook-signature"]
    assert signature == "v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE="


def test_a_program_is_told_and_can_check_who_says_so(
    api: Api, mira: str, base: str, receiver: Receiver
) -> None:
    hook = add(api, mira, base, "ticket.changed", "ticket.added")
    secret = hook.pop("secret")
    assert hook["events"] == ["ticket.added", "ticket.changed"]
    assert api.call("GET", f"{base}/webhooks", token=mira) == (200, [hook])

    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    ticket = api.post(f"{base}/tickets", 201, mira, title="Cable is torn", site_id=site)["id"]
    [message] = receiver.told()
    organisation = base.split("/")[-1]
    assert message["type"] == "ticket.added"
    assert message["data"] == {"organisation_id": organisation, "id": ticket, "site_id": site}
    assert datetime.fromisoformat(message["timestamp"]).tzinfo == UTC

    [(url, _, headers, content)] = receiver.got
    assert url == URL
    said = f"{headers['webhook-id']}.{headers['webhook-timestamp']}.".encode() + content
    key = base64.b64decode(secret.removeprefix("whsec_"))
    expected = base64.b64encode(hmac.digest(key, said, hashlib.sha256)).decode()
    assert headers["webhook-signature"] == f"v1,{expected}"

    # Once is enough.
    assert receiver.told() == []
    [delivery] = api.call("GET", f"{base}/webhooks/{hook['id']}/deliveries", token=mira)[1]
    assert delivery["id"] == headers["webhook-id"]
    assert (delivery["state"], delivery["tries"], delivery["status"]) == ("delivered", 1, 200)
    assert delivery["next_at"] is None


def test_everything_that_a_program_can_be_told(
    api: Api, mira: str, base: str, receiver: Receiver, owner: Engine
) -> None:
    add(api, mira, base, *webhooks.EVENTS)
    # Another organisation hears nothing of it.
    other = f"/organisations/{api.organisation(mira, 'Other')}"
    add(api, mira, other, *webhooks.EVENTS, url="https://other.example")
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")
    here = {"organisation": base.split("/")[-1], "station": station["id"], "site": site}

    def types(statement: str) -> list[str]:
        do(owner, statement, **here)
        told = receiver.told()
        assert {url for url, *_ in receiver.got} <= {URL}
        return [message["type"] for message in told]

    began = (
        "INSERT INTO charging_sessions"
        " (organisation_id, station_id, transaction_id, started_at, ended_at)"
        " VALUES (:organisation, :station, '{}', now(), {})"
    )
    assert types(began.format(1, "NULL")) == ["session.started"]
    assert types("UPDATE charging_sessions SET power_w = 11000") == []
    assert types("UPDATE charging_sessions SET ended_at = now()") == ["session.ended"]
    assert types("UPDATE charging_sessions SET ended_at = now() + interval '1 second'") == []
    # A station that was offline reports the start and the end together.
    assert types(began.format(2, "now()")) == ["session.started", "session.ended"]

    do(
        owner,
        "INSERT INTO price_lists (organisation_id, name) VALUES (:organisation, 'Usual')",
        organisation=here["organisation"],
    )
    do(
        owner,
        "INSERT INTO price_list_versions (organisation_id, price_list_id, valid_from, prices)"
        " SELECT organisation_id, id, now() + interval '1 day', '{}' FROM price_lists",
    )
    billed = (
        "INSERT INTO session_costs (organisation_id, session_id, price_version_id, currency,"
        " total, tax, lines) SELECT session.organisation_id, session.id, version.id, 'EUR', 0, 0,"
        " '[]' FROM charging_sessions AS session JOIN price_list_versions AS version"
        " USING (organisation_id) WHERE transaction_id = '1'"
    )
    assert types(billed) == ["session.billed"]
    with owner.connect() as db:
        session = db.scalar(text("SELECT id FROM charging_sessions WHERE transaction_id = '1'"))
    # The session, not the row with its cost.
    assert receiver.got[0][1]["data"]["id"] == str(session)

    raised = (
        "INSERT INTO alarms (organisation_id, kind, site_id, station_id, since)"
        " VALUES (:organisation, 'offline', :site, :station, now())"
    )
    assert types(raised) == ["alarm.raised"]
    assert receiver.got[0][1]["data"].keys() == {"organisation_id", "id", "site_id", "station_id"}
    assert types("UPDATE alarms SET taken_at = now()") == []
    assert types("UPDATE alarms SET closed_at = now()") == ["alarm.closed"]

    ticket = api.post(f"{base}/tickets", 201, mira, title="Cable is torn", site_id=site)["id"]
    assert [message["type"] for message in receiver.told()] == ["ticket.added"]
    api.call("PATCH", f"{base}/tickets/{ticket}", {"priority": "high"}, mira)
    assert [message["type"] for message in receiver.told()] == ["ticket.changed"]
    assert types("UPDATE tickets SET title = title") == []

    invoice = (
        "INSERT INTO invoices (organisation_id, number, payment_id, currency, total, tax, content)"
        " VALUES (:organisation, '1', uuidv7(), 'EUR', 100, 19, '{}')"
    )
    assert types(invoice) == ["invoice.issued"]


def test_it_is_tried_again_with_the_same_id(
    api: Api, mira: str, base: str, receiver: Receiver, owner: Engine
) -> None:
    hook = add(api, mira, base, "alarm.raised")
    log = f"{base}/webhooks/{hook['id']}/deliveries"
    api.post(f"{base}/webhooks/{hook['id']}/test", 202, mira)
    api.post(f"{base}/webhooks/{hook['id']}/test", 202, mira)

    receiver.answer = 500
    [first] = receiver.told()  # after a failure, the other one waits as well
    id_, body = receiver.got[0][2]["webhook-id"], receiver.got[0][3]
    assert receiver.told() == []
    failing = api.call("GET", log, token=mira)[1][-1]
    assert (failing["id"], failing["state"], failing["status"]) == (id_, "waiting", 500)
    assert failing["next_at"] is not None
    assert api.call("GET", f"{base}/webhooks", token=mira)[1][0]["failing_since"] is not None

    receiver.answer = Undelivered("timeout")
    do(owner, "UPDATE webhooks SET rests_until = now()")
    assert len(receiver.told()) == 1  # the one that wasn't tried yet
    assert api.call("GET", log, token=mira)[1][0]["problem"] == "timeout"

    receiver.answer = 204
    do(owner, "UPDATE webhooks SET rests_until = now()")
    do(owner, "UPDATE webhook_deliveries SET next_at = created_at")
    assert receiver.told()[0] == first
    assert (receiver.got[0][2]["webhook-id"], receiver.got[0][3]) == (id_, body)
    assert len(receiver.got) == 2
    assert {one["state"] for one in api.call("GET", log, token=mira)[1]} == {"delivered"}
    assert api.call("GET", f"{base}/webhooks", token=mira)[1][0]["failing_since"] is None


def test_a_message_fails_after_its_last_try(
    api: Api, mira: str, base: str, receiver: Receiver, owner: Engine
) -> None:
    hook = add(api, mira, base, "alarm.raised")
    url = f"{base}/webhooks/{hook['id']}"
    api.post(f"{url}/test", 202, mira)
    receiver.answer = 500
    tries = 0
    while receiver.told():
        tries += 1
        do(owner, "UPDATE webhooks SET rests_until = NULL")
        do(owner, "UPDATE webhook_deliveries SET next_at = now()")
    assert tries == len(deliveries.BREAKS) + 1
    [failed] = api.call("GET", f"{url}/deliveries?state=failed", token=mira)[1]
    assert (failed["tries"], failed["next_at"]) == (tries, None)
    assert api.call("GET", f"{url}/deliveries?state=waiting", token=mira) == (200, [])

    # By hand it goes out again, even one that has arrived.
    receiver.answer = 200
    for _ in range(2):
        api.post(f"{url}/deliveries/{failed['id']}/send-again", 202, mira)
        assert len(receiver.told()) == 1
        assert receiver.got[0][2]["webhook-id"] == failed["id"]


def test_a_webhook_is_given_up(
    api: Api, mira: str, base: str, receiver: Receiver, owner: Engine
) -> None:
    hook = add(api, mira, base, "alarm.raised")
    url = f"{base}/webhooks/{hook['id']}"
    api.post(f"{url}/test", 202, mira)
    receiver.answer = 410
    assert len(receiver.told()) == 1
    assert api.call("GET", f"{base}/webhooks", token=mira)[1][0]["paused"] == "gone"
    assert api.post(f"{url}/test", 409, mira)["code"] == "webhook_paused"

    assert api.call("PATCH", url, {"paused": False}, mira)[0] == 204
    api.post(f"{url}/test", 202, mira)
    receiver.answer = 503
    assert len(receiver.told()) == 1
    do(
        owner,
        "UPDATE webhooks SET rests_until = NULL, failing_since = now() - interval '73 hours'",
    )
    do(owner, "UPDATE webhook_deliveries SET next_at = now()")
    assert len(receiver.told()) == 1
    assert api.call("GET", f"{base}/webhooks", token=mira)[1][0]["paused"] == "failing"
    last, *_ = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert (last["action"], last["actor"]) == ("webhook.given_up", None)
    assert last["details"] == {"host": "erp.example", "why": "failing"}

    # What waited goes out once it goes on.
    receiver.answer = 200
    assert api.call("PATCH", url, {"paused": False}, mira)[0] == 204
    do(owner, "UPDATE webhook_deliveries SET next_at = now()")
    assert len(receiver.told()) == 1


def test_a_paused_webhook_hears_nothing(api: Api, mira: str, base: str, receiver: Receiver) -> None:
    hook = add(api, mira, base, "ticket.added")
    url = f"{base}/webhooks/{hook['id']}"
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    assert api.call("PATCH", url, {"paused": True}, mira)[0] == 204
    api.post(f"{base}/tickets", 201, mira, title="While it was paused", site_id=site)
    assert api.call("PATCH", url, {"paused": False}, mira)[0] == 204
    assert receiver.told() == []

    # Another address and other events count from then on.
    change = {"url": "https://new.example", "events": ["ticket.changed"]}
    assert api.call("PATCH", url, change, mira)[0] == 204
    ticket = api.post(f"{base}/tickets", 201, mira, title="Torn", site_id=site)["id"]
    api.call("PATCH", f"{base}/tickets/{ticket}", {"priority": "high"}, mira)
    assert [message["type"] for message in receiver.told()] == ["ticket.changed"]
    assert receiver.got[0][0] == "https://new.example"
    actions = [entry["action"] for entry in api.call("GET", f"{base}/audit-log", token=mira)[1]]
    assert actions.count("webhook.paused") == actions.count("webhook.went_on") == 1

    assert api.call("DELETE", url, token=mira)[0] == 204
    assert api.call("GET", f"{url}/deliveries", token=mira)[0] == 404
    assert api.call("DELETE", url, token=mira)[0] == 404


def test_what_happens_is_saved_although_a_webhook_is_being_deleted(
    api: Api, mira: str, base: str, owner: Engine
) -> None:
    add(api, mira, base, "session.started")
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")
    waits = text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'")
    with owner.connect() as deleting, ThreadPoolExecutor(1) as other:
        deleting.execute(text("DELETE FROM webhooks"))
        recording = other.submit(
            do,
            owner,
            "INSERT INTO charging_sessions"
            " (organisation_id, station_id, transaction_id, started_at)"
            " VALUES (:organisation, :station, '1', now())",
            organisation=base.split("/")[-1],
            station=station["id"],
        )
        until = time.monotonic() + 10
        while time.monotonic() < until and not deleting.scalar(waits):
            time.sleep(0.02)
        deleting.commit()
        recording.result(timeout=10)


@pytest.mark.parametrize(
    "url",
    [
        "http://erp.example",
        "erp.example",
        "https://",
        "https://user:pw@erp.example",
        "https://erp.example/#x",
        "https://erp.example/a b",
        "https://erp.example:x",
        "https://erp.example/ü",
    ],
)
def test_only_addresses_that_work(api: Api, mira: str, base: str, url: str) -> None:
    refused = api.post(f"{base}/webhooks", 422, mira, url=url, events=["alarm.raised"])
    assert refused["fields"] == {"url": "invalid"}


def test_what_a_webhook_needs(api: Api, mira: str, base: str) -> None:
    api.post(f"{base}/webhooks", 422, mira, url=URL, events=[])
    api.post(f"{base}/webhooks", 422, mira, url=URL, events=["webhook.test"])
    hook = add(api, mira, base, "alarm.raised")
    assert api.call("PATCH", f"{base}/webhooks/{hook['id']}", {}, mira)[0] == 422
    for _ in range(webhooks.MOST - 1):
        add(api, mira, base, "alarm.raised")
    again = api.post(f"{base}/webhooks", 409, mira, url=URL, events=["alarm.raised"])
    assert again["code"] == "too_many_webhooks"


def test_without_the_right_key(
    api: Api, mira: str, base: str, receiver: Receiver, owner: Engine
) -> None:
    hook = add(api, mira, base, "alarm.raised")
    api.post(f"{base}/webhooks/{hook['id']}/test", 202, mira)
    receiver.sender._vault = Fernet(Fernet.generate_key())
    assert receiver.told() == []
    [delivery] = api.call("GET", f"{base}/webhooks/{hook['id']}/deliveries", token=mira)[1]
    assert (delivery["state"], delivery["problem"]) == ("waiting", "no_secret")
    with owner.connect() as db:
        assert hook["secret"].encode() not in db.scalar(text("SELECT secret FROM webhooks"))
    api._app.state.vault = None
    refused = api.post(f"{base}/webhooks", 409, mira, url=URL, events=["alarm.raised"])
    assert refused["code"] == "no_webhooks"


def test_old_deliveries_are_deleted(api: Api, mira: str, base: str, owner: Engine) -> None:
    hook = add(api, mira, base, "alarm.raised")
    url = f"{base}/webhooks/{hook['id']}"
    api.post(f"{url}/test", 202, mira)
    api.post(f"{url}/test", 202, mira)
    old, new = sorted(one["id"] for one in api.call("GET", f"{url}/deliveries", token=mira)[1])
    before = api.call("GET", f"{url}/deliveries?before={new}", token=mira)[1]
    assert [one["id"] for one in before] == [old]
    do(
        owner,
        "UPDATE webhook_deliveries SET created_at = now() - interval '31 days' WHERE id = :id",
        id=old,
    )
    api.in_server(background.clean_up)
    assert [one["id"] for one in api.call("GET", f"{url}/deliveries", token=mira)[1]] == [new]
