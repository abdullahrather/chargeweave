"""What the processes measure about themselves, and what they must not tell."""

import asyncio
import contextlib
import logging
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader, NumberDataPoint
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker
from websockets import InvalidStatus

from chargeweave import watching
from chargeweave.balancing import Balancer
from chargeweave.database import connect

from .conftest import Api
from .test_gateway import BOOT_16, Charger, Setup, setup

__all__ = ["setup"]


class Seen:
    def __init__(self) -> None:
        self._reader = InMemoryMetricReader()
        self._spans = InMemorySpanExporter()
        # Works once in a process, so all tests share it.
        watching.start(Resource.create(), self._reader, SimpleSpanProcessor(self._spans))

    def points(self, name: str) -> list[tuple[dict[str, Any], Any]]:
        """What was measured, with what it is about: the values, or how many for durations."""
        data = self._reader.get_metrics_data()
        return [
            (
                dict(point.attributes or {}),
                point.value if isinstance(point, NumberDataPoint) else point.count,
            )
            for resource in (data.resource_metrics if data else [])
            for scope in resource.scope_metrics
            for metric in scope.metrics
            if metric.name == f"chargeweave.{name}"
            for point in metric.data.data_points
        ]

    def count(self, name: str, **about: Any) -> float:
        return sum(value for found, value in self.points(name) if about.items() <= found.items())

    def spans(self) -> list[ReadableSpan]:
        found = [*self._spans.get_finished_spans()]
        self._spans.clear()
        return found


@pytest.fixture(scope="module")
def everything() -> Seen:
    return Seen()


@pytest.fixture
def seen(everything: Seen) -> Iterator[Seen]:
    everything.spans()
    yield everything


def test_requests_are_told_by_their_pattern_only(seen: Seen, api: Api) -> None:
    token = api.account("mira@example.com")
    base = f"/organisations/{api.organisation(token)}"
    assert api.call("GET", f"{base}/search?q=04A1B2", None, token)[0] == 200
    assert api.call("GET", "/nowhere/04A1B2")[0] == 404
    api.call("GET", "/healthz")

    pattern = "/organisations/{organisation_id}/search"
    assert seen.count("request.duration", route=pattern, method="GET", status=200) == 1
    assert seen.count("request.duration", route="unknown", status=404) == 1
    assert not seen.count("request.duration", route="/healthz")
    assert seen.count("query.duration") > 0

    spans = seen.spans()
    names = {span.name for span in spans}
    assert {f"GET {pattern}", "GET unknown", "SELECT"} <= names
    told = "".join(span.to_json() for span in spans)
    assert "04A1B2" not in told
    assert "mira@example.com" not in told


def test_what_goes_wrong_is_told_without_its_message(seen: Seen) -> None:
    before = seen.count("errors", logger="chargeweave.costs")
    logging.getLogger("chargeweave.costs").error("the cost of card 04A1B2 is unknown")
    logging.getLogger("chargeweave.costs").warning("not that bad")
    logging.getLogger("opentelemetry.exporter").error("nobody listens")
    assert seen.count("errors", logger="chargeweave.costs") == before + 1
    assert not seen.count("errors", logger="opentelemetry.exporter")

    with pytest.raises(ValueError, match="04A1B2"), watching.span("try"):
        raise ValueError("04A1B2")
    [failed] = seen.spans()
    assert failed.status.description == "ValueError"
    assert "04A1B2" not in failed.to_json()


def test_a_failed_statement_does_not_tell_its_values(seen: Seen, database_url: str) -> None:
    async def fail() -> None:
        engine = connect(database_url)
        with watching.span("around it"):
            async with engine.connect() as db:
                with pytest.raises(DBAPIError):
                    await db.execute(text("SELECT CAST(:value AS integer)"), {"value": "04A1B2"})
        await engine.dispose()

    asyncio.run(fail())
    failed = next(span for span in seen.spans() if span.status.description)
    assert failed.name == "SELECT"
    assert "CAST" in str((failed.attributes or {})["db.query.text"])
    assert "04A1B2" not in failed.to_json()


def test_messages_of_stations_are_measured(seen: Seen, setup: Setup) -> None:
    async def scenario() -> None:
        with pytest.raises(InvalidStatus):
            await setup.connect(password="wrong")
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", BOOT_16)
            assert seen.count("connected") == 1
            await charger.say([2, "a", "MakeCoffee", {}])
            await charger.say([2, "b", "Heartbeat", {}])

    refused = seen.count("refused", reason="unknown")
    setup.run(scenario)
    assert seen.count("refused", reason="unknown") == refused + 1
    assert seen.count("connected") == 0
    for action in ("BootNotification", "Heartbeat", "unknown"):
        assert seen.count("message.duration", action=action, version="1.6") == 1, action
    assert not seen.count("message.duration", action="MakeCoffee")
    boot = next(span for span in seen.spans() if span.name == "BootNotification")
    assert (boot.attributes or {})["station.id"] == setup.station["id"]


async def measure(database_url: str) -> None:
    engine = connect(database_url)
    with contextlib.suppress(TimeoutError):
        async with asyncio.timeout(1):
            await watching.measure_network(async_sessionmaker(engine))
    await engine.dispose()


def test_the_network_is_measured_over_all_organisations(
    seen: Seen, api: Api, owner: Engine, database_url: str
) -> None:
    for name in ("mira", "jonas"):
        token = api.account(f"{name}@example.com")
        base = f"/organisations/{api.organisation(token)}"
        site = api.post(f"{base}/sites", 201, token, name="Harbour", address="Kiel")["id"]
        for number in (1, 2):
            path = f"{base}/sites/{site}/stations"
            api.post(path, 201, token, name=f"S{number}", identity=f"CW-{number}")
        api.post(
            f"{base}/webhooks", 201, token, url="https://hooks.example/", events=["alarm.raised"]
        )
    with owner.begin() as db:
        for statement in (
            # One is connected, one only seems to be.
            """UPDATE stations SET connection_id = uuidv7(),
                last_seen_at = now() - CASE name WHEN 'S1' THEN interval '1 minute'
                    ELSE interval '1 hour' END""",
            """INSERT INTO charging_sessions
                (organisation_id, station_id, transaction_id, started_at, ended_at, cost_due)
                SELECT organisation_id, id, name, now() - interval '1 hour',
                    CASE name WHEN 'S2' THEN now() - interval '10 minutes' END, name = 'S2'
                FROM stations""",
            """INSERT INTO webhook_deliveries (organisation_id, webhook_id, type, data, next_at)
                SELECT organisation_id, id, 'alarm.raised', '{}', now() - interval '5 minutes'
                FROM webhooks""",
            "INSERT INTO gateways (id, seen_at) VALUES (uuidv7(), now()), (uuidv7(), '2026-01-01')",
        ):
            db.execute(text(statement))

    asyncio.run(measure(database_url))
    found = {
        name: seen.count(f"network.{name}")
        for name in ("stations", "stations_online", "sessions", "alarms", "gateways")
    }
    assert found == {
        "stations": 4,
        "stations_online": 2,
        "sessions": 2,
        "alarms": 0,
        "gateways": 1,
    }
    assert seen.count("network.unbilled_for") == pytest.approx(600, abs=30)
    assert seen.count("network.untold_for") == pytest.approx(300, abs=30)
    assert seen.count("network.database_bytes") > 1_000_000
    assert seen.points("network.backup_age") == []


def test_the_age_of_the_last_copy_is_measured(seen: Seen, owner: Engine, database_url: str) -> None:
    with owner.begin() as db:
        db.execute(
            text("""INSERT INTO backups (bytes, finished_at)
                VALUES (1, now() - interval '3 days'), (1, now() - interval '2 hours')""")
        )
    try:
        asyncio.run(measure(database_url))
    finally:
        with owner.begin() as db:
            db.execute(text("DELETE FROM backups"))
    assert seen.count("network.backup_age") == pytest.approx(7200, abs=30)


def test_load_management_tells_how_late_it_is(seen: Seen) -> None:
    async def scenario() -> None:
        balancer = Balancer(AsyncMock())
        place = (uuid4(), uuid4())
        balancer._next = {place: time.monotonic() - 20, (uuid4(), uuid4()): float("-inf")}
        balancer._take()

    asyncio.run(scenario())
    assert seen.count("sharing.late") == pytest.approx(20, abs=1)


def test_nothing_starts_unless_somebody_wants_to_know(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [name for name in os.environ if name.startswith("OTEL_")]:
        monkeypatch.delenv(name)
    monkeypatch.setattr(watching, "start", AsyncMock(side_effect=AssertionError))

    async def scenario() -> None:
        async with watching.watched("api") as measured:
            assert not measured

    asyncio.run(scenario())


def test_a_process_ends_soon_when_nobody_listens() -> None:
    """In a process of its own, since it can only start once in each."""
    program = """
import asyncio
from chargeweave import watching

async def main():
    async with watching.watched("api") as measured:
        assert measured
        with watching.span("work"):
            await asyncio.sleep(1.1)

asyncio.run(main())
"""
    nobody = {"OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:9"}
    began = time.monotonic()
    ended = subprocess.run(  # noqa: S603
        [sys.executable, "-c", program], env={**os.environ, **nobody}, timeout=30
    )
    assert ended.returncode == 0
    assert time.monotonic() - began < 10
