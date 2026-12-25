"""What each process measures about itself, and traces of what it does.

It goes to whatever speaks OpenTelemetry, once the environment says where that is, with the names
that OpenTelemetry has for it: OTEL_EXPORTER_OTLP_ENDPOINT and the others. Until then nothing is
kept or sent. Neither measures nor traces say who asked, from where, or for what exactly: addresses
of requests hold card numbers and searches, so only the pattern of an address is told.
"""

import asyncio
import contextlib
import logging
import os
import time
from collections.abc import AsyncIterator, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import MetricReader, PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from sqlalchemy import Engine, event, text
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from chargeweave.database import UNREACHABLE, Sessions

log = logging.getLogger(__name__)

# In seconds. Each belongs to one process, and is there once for each that runs.
EVERY = 15
TICK = 1.0
# How long sending may take, also at the end, when the process has to be gone soon.
PATIENCE = 3.0

STEPS = [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30]
METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}

tracer = trace.get_tracer("chargeweave")
_meter = metrics.get_meter("chargeweave")


def _seconds(name: str, description: str) -> metrics.Histogram:
    return _meter.create_histogram(
        f"chargeweave.{name}", "s", description, explicit_bucket_boundaries_advisory=STEPS
    )


request_seconds = _seconds("request.duration", "From a request until its answer begins")
message_seconds = _seconds("message.duration", "Saving and answering a station's message")
query_seconds = _seconds("query.duration", "What the database takes for a statement")
sharing_seconds = _seconds("sharing.duration", "Sharing the power of one site")
tick_seconds = _seconds("tick.delay", "How long work that is ready waits for the process")
sharing_late = _meter.create_gauge(
    "chargeweave.sharing.late", "s", "How long the site that waits longest should have been seen to"
)
connected = _meter.create_up_down_counter(
    "chargeweave.connected", "{station}", "Stations connected to this gateway"
)
refused = _meter.create_counter("chargeweave.refused", "{station}", "Stations not let in")
errors = _meter.create_counter("chargeweave.errors", "{error}", "Errors in the log")
ai_tokens = _meter.create_counter("chargeweave.ai", "{token}", "What the AI read and wrote")

# By the columns of network_measures() and backup_measures() in the database.
_network = {
    name: _meter.create_gauge(f"chargeweave.network.{name}", unit, description)
    for name, unit, description in (
        ("stations", "{station}", "Stations of all organisations"),
        ("stations_online", "{station}", "Those that are connected"),
        ("sessions", "{session}", "Cars that are charging or waiting to"),
        ("alarms", "{alarm}", "Open alarms"),
        ("gateways", "{gateway}", "Gateways that give signs of life"),
        ("unbilled_for", "s", "How long the oldest session without a cost has been over"),
        ("untold_for", "s", "How long the oldest news for a webhook has been due"),
        ("database_bytes", "By", "The size of the database"),
        ("backup_age", "s", "How old the last copy of the database is"),
        ("unsaved_for", "s", "How long nobody has added changes to the backups"),
    )
}


@contextlib.contextmanager
def span(name: str) -> Iterator[trace.Span]:
    """What goes on inside it belongs to it."""
    with tracer.start_as_current_span(
        name, record_exception=False, set_status_on_exception=False
    ) as made:
        try:
            yield made
        except Exception as error:
            _mark(made, error)
            raise


def _mark(failed: trace.Span, error: BaseException) -> None:
    # Only what kind of error it is: its message may hold names, addresses or card numbers.
    failed.set_status(trace.StatusCode.ERROR, type(error).__name__)


@contextlib.asynccontextmanager
async def watched(process: str) -> AsyncIterator[bool]:
    """Measures the process while it runs, if anybody wants to know. Whether that is so."""
    everything = "OTEL_EXPORTER_OTLP_ENDPOINT" in os.environ
    measured = everything or "OTEL_EXPORTER_OTLP_METRICS_ENDPOINT" in os.environ
    traced = everything or "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT" in os.environ
    if not measured and not traced:
        yield False
        return
    about = {"service.name": f"chargeweave-{process}", "service.instance.id": uuid4().hex[:8]}
    stop = start(
        Resource.create(about),
        PeriodicExportingMetricReader(OTLPMetricExporter(timeout=PATIENCE)) if measured else None,
        BatchSpanProcessor(OTLPSpanExporter(timeout=PATIENCE)) if traced else None,
    )
    ticking = asyncio.create_task(_tick())
    try:
        yield measured
    finally:
        ticking.cancel()
        # It sends what is left, and that must not hold up what else has to end.
        await asyncio.to_thread(stop)


def start(resource: Resource, reader: MetricReader | None, spans: SpanProcessor | None) -> Any:
    """Works once in a process. Returns what ends it."""
    meters = MeterProvider([reader] if reader else [], resource, shutdown_on_exit=False)
    tracers = TracerProvider(resource=resource, shutdown_on_exit=False)
    if reader:
        metrics.set_meter_provider(meters)
    if spans:
        tracers.add_span_processor(spans)
        trace.set_tracer_provider(tracers)
    logging.getLogger().addHandler(_Errors(logging.ERROR))
    event.listen(Engine, "before_cursor_execute", _before)
    event.listen(Engine, "after_cursor_execute", _after)
    event.listen(Engine, "handle_error", _failed)

    def stop() -> None:
        with ThreadPoolExecutor() as both:
            both.submit(tracers.shutdown)
            both.submit(meters.shutdown)

    return stop


class Watched:
    """Measures and traces each request."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/healthz":
            await self._app(scope, receive, send)
            return
        method = scope["method"] if scope["method"] in METHODS else "other"
        began = time.perf_counter()
        status = 0

        def answered(code: int) -> None:
            nonlocal status
            status = code
            # Known only now. Whatever isn't there stays out: anybody can ask for anything.
            route = getattr(scope.get("route"), "path_format", "unknown")
            about = {"method": method, "route": route, "status": code}
            request_seconds.record(time.perf_counter() - began, about)
            made.update_name(f"{method} {route}")
            made.set_attributes(about)

        async def watch(message: Message) -> None:
            if message["type"] == "http.response.start":
                answered(message["status"])
            await send(message)

        with span(method) as made:
            try:
                await self._app(scope, receive, watch)
            except Exception:
                if not status:
                    answered(500)
                raise


async def measure_network(sessions: Sessions) -> None:
    """What only the database knows. Every API server tells the same."""
    while True:
        try:
            async with sessions() as db:
                found = await db.execute(
                    text("SELECT * FROM network_measures(), backup_measures()")
                )
                for name, value in found.one()._mapping.items():
                    if value is not None:
                        _network[name].set(float(value))
        except UNREACHABLE as error:
            log.error("the network was not measured: %r", error)
        await asyncio.sleep(EVERY)


async def _tick() -> None:
    while True:
        due = time.perf_counter() + TICK
        await asyncio.sleep(TICK)
        tick_seconds.record(max(time.perf_counter() - due, 0))


class _Errors(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        # Whoever can't be told doesn't need to be told that.
        if not record.name.startswith("opentelemetry"):
            errors.add(1, {"logger": record.name})


def _before(_: Any, __: Any, statement: str, ___: Any, context: Any, ____: Any) -> None:
    if context is None:
        return
    made = None
    # Without anything around it, it would be a trace of its own, thousands of times a day.
    if trace.get_current_span().is_recording():
        # The values aren't in it.
        made = tracer.start_span(statement.split(None, 1)[0].upper())
        made.set_attribute("db.query.text", statement[:2000])
    context.watched = (time.perf_counter(), made)


def _after(_: Any, __: Any, ___: Any, ____: Any, context: Any, _____: Any) -> None:
    if watched := getattr(context, "watched", None):
        began, made = watched
        context.watched = None
        query_seconds.record(time.perf_counter() - began)
        if made:
            made.end()


def _failed(failure: Any) -> None:
    context = failure.execution_context
    if (watched := getattr(context, "watched", None)) and watched[1]:
        _mark(watched[1], failure.original_exception)
    _after(None, None, None, None, context, None)
