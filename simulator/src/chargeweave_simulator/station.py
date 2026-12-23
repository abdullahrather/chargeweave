"""A charging station: its charging points, the cars at them, and what it reports.

How it says so depends on the version of OCPP: see v16.py and v201.py.
"""

import asyncio
import base64
import logging
import random
import time
from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Awaitable, Callable, Coroutine, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from ocpp.charge_point import ChargePoint
from ocpp.exceptions import OCPPError
from websockets import ConnectionClosed, InvalidHandshake
from websockets.asyncio.client import ClientConnection, connect
from websockets.typing import Subprotocol

from chargeweave_simulator.car import Car, any_car

log = logging.getLogger(__name__)

# Seconds before connecting again. It doubles each time, up to a minute.
FIRST_WAIT = 1.0

type Status = Literal[
    "available", "preparing", "charging", "suspended_by_car", "finishing", "unavailable"
]


@dataclass
class Settings:
    vendor: str = "Chargeweave"
    model: str = "Simulator"
    points: int = 2
    # What each charging point can give.
    power_w: float = 22_000
    # Batteries fill this many times as fast as real ones.
    speed: float = 1
    meter_seconds: float = 10
    # Cars come and go by themselves.
    cars: bool = False
    # What their drivers hold to the station.
    cards: Sequence[str] = ("SIM-1", "SIM-2", "SIM-3")
    # In place of what the server asks for.
    heartbeat_seconds: float | None = None
    # Told how long each answer took.
    answered: Callable[[str, float], None] | None = None


@dataclass
class Session:
    """A car's charging session. The id is the station's in 2.0.1, and the server's in 1.6."""

    point: Point
    card: str
    id: str = field(default_factory=lambda: str(uuid4()))
    remote_start_id: int | None = None
    messages: int = 0


@dataclass
class Point:
    """A charging point with one cable."""

    evse: int
    meter_wh: float = 0
    power_w: float = 0
    available: bool = True
    car: Car | None = None
    session: Session | None = None
    has_charged: bool = False  # the car that is here

    @property
    def car_is_done(self) -> bool:
        return self.car is not None and self.car.is_done

    @property
    def status(self) -> Status:
        if self.session and self.car:
            return "suspended_by_car" if self.car.is_done else "charging"
        if not self.available:
            return "unavailable"
        if not self.car:
            return "available"
        return "finishing" if self.has_charged else "preparing"


@dataclass(frozen=True)
class Reading:
    """What a charging point's meter and car said at one moment."""

    at: datetime
    energy_wh: int
    power_w: int
    soc: float | None
    status: Status


class Talk(ChargePoint, ABC):
    """A connection to the server, in one version of OCPP."""

    subprotocol: Subprotocol

    def __init__(self, station: Station, connection: ClientConnection) -> None:
        super().__init__(station.identity, connection, response_timeout=30)
        self.station = station

    async def ask(self, request: Any) -> Any:
        started = time.perf_counter()
        answer = await self.call(request, suppress=False)
        if self.station.settings.answered:
            self.station.settings.answered(type(request).__name__, time.perf_counter() - started)
        return answer

    @abstractmethod
    async def boot(self) -> tuple[bool, int]:
        """Says what the station is. Returns whether the server wants it, and the seconds between
        heartbeats, or until it may ask again."""

    @abstractmethod
    async def heartbeat(self) -> None: ...

    @abstractmethod
    async def status(self, evse: int, status: Status) -> None: ...

    @abstractmethod
    async def authorised(self, card: str) -> bool:
        """Asks the server whether the card may charge."""

    @abstractmethod
    async def started(self, session: Session, reading: Reading) -> bool:
        """Returns whether the server lets the session go on."""

    @abstractmethod
    async def measured(self, session: Session, reading: Reading) -> None: ...

    @abstractmethod
    async def ended(self, session: Session, reading: Reading, reason: str) -> None: ...


class Station:
    def __init__(
        self,
        identity: str,
        settings: Settings,
        version: type[Talk],
        chance: random.Random | None = None,
    ) -> None:
        self.identity = identity
        self.settings = settings
        self.points = [Point(evse) for evse in range(1, settings.points + 1)]
        self._version = version
        self._chance = chance or random.Random()  # noqa: S311  # for cars, not for secrets
        # What the server has to know, in order. It stays here until the server has answered.
        self._outbox: deque[Callable[[Talk], Awaitable[None]]] = deque()
        self._news = asyncio.Event()
        self._connection: ClientConnection | None = None
        self._tasks: set[asyncio.Task[None]] = set()

    # The connection

    async def run(self, address: str, password: str) -> None:
        """Runs the station until it is cancelled. It connects again when the connection is lost."""
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self._charge_cars())
            if self.settings.cars:
                for point in self.points:
                    tasks.create_task(self._drivers(point))
            wait = FIRST_WAIT
            while True:
                try:
                    async with self._connect(address, password) as connection:
                        wait = FIRST_WAIT
                        await self._talk(connection)
                except (
                    OSError,
                    InvalidHandshake,
                    ConnectionClosed,
                    TimeoutError,
                    OCPPError,
                ) as error:
                    log.warning("%s: %s; connecting again in %.0f s", self.identity, error, wait)
                await asyncio.sleep(wait * self._chance.uniform(0.5, 1))
                wait = min(wait * 2, 60)

    def _connect(self, address: str, password: str) -> connect:
        credentials = base64.b64encode(f"{self.identity}:{password}".encode()).decode()
        return connect(
            f"{address.rstrip('/')}/{self.identity}",
            subprotocols=[self._version.subprotocol],
            additional_headers={"Authorization": f"Basic {credentials}"},
            compression=None,
            open_timeout=30,
        )

    async def _talk(self, connection: ClientConnection) -> None:
        talk = self._version(self, connection)
        self._connection = connection
        working = [asyncio.create_task(talk.start()), asyncio.create_task(self._report(talk))]
        try:
            await asyncio.wait(working, return_when=asyncio.FIRST_COMPLETED)
        finally:
            self._connection = None
            for task in working:
                task.cancel()
            results = await asyncio.gather(*working, return_exceptions=True)
        for result in results:
            if isinstance(result, Exception):
                raise result

    async def _report(self, talk: Talk) -> None:
        while True:
            accepted, seconds = await talk.boot()
            if accepted:
                break
            await asyncio.sleep(seconds or 60)
        interval = self.settings.heartbeat_seconds or seconds
        log.info("%s: connected", self.identity)
        for point in self.points:
            await talk.status(point.evse, point.status)
        while True:
            while self._outbox:
                try:
                    await self._outbox[0](talk)
                except OCPPError as error:
                    log.error("%s: the server refused a message: %s", self.identity, error)
                self._outbox.popleft()
            self._news.clear()
            try:
                async with asyncio.timeout(interval):
                    await self._news.wait()
            except TimeoutError:
                await talk.heartbeat()

    def _tell(self, message: Callable[[Talk], Awaitable[None]]) -> None:
        self._outbox.append(message)
        self._news.set()

    def _tell_status(self, point: Point) -> None:
        evse, status = point.evse, point.status
        self._tell(lambda talk: talk.status(evse, status))

    # Cars and their drivers

    def plug_in(self, evse: int, car: Car) -> None:
        point = self._point(evse)
        point.car = car
        point.has_charged = False
        log.info("%s: a car at charging point %d, %.0f %%", self.identity, evse, car.soc)
        self._tell_status(point)

    def start(self, evse: int, card: str, remote_start_id: int | None = None) -> None:
        point = self._point(evse)
        session = point.session = Session(point, card, remote_start_id=remote_start_id)
        reading = self._read(point)
        log.info("%s: charging point %d starts charging", self.identity, evse)

        async def tell(talk: Talk) -> None:
            if not await talk.started(session, reading) and point.session is session:
                self._refused(card)
                self.stop(evse, "DeAuthorized")

        self._tell(tell)
        self._tell_status(point)

    async def hold_card(self, evse: int, card: str) -> bool:
        """Starts charging if the server accepts the card, or can't be asked."""
        if self._connection:
            verdict = asyncio.get_running_loop().create_future()

            async def ask(talk: Talk) -> None:
                accepted = await talk.authorised(card)
                if not verdict.done():
                    verdict.set_result(accepted)

            self._tell(ask)
            if not await verdict:
                self._refused(card)
                return False
        if self._point(evse).session or not self._point(evse).car:
            return False
        self.start(evse, card)
        return True

    def _refused(self, card: str) -> None:
        log.warning("%s: card %s was refused. The server has to know it.", self.identity, card)

    def stop(self, evse: int, reason: str) -> None:
        point = self._point(evse)
        session = point.session
        if not session:
            return
        point.session = None
        point.has_charged = True
        point.power_w = 0
        reading = self._read(point)
        log.info("%s: charging point %d stops charging: %s", self.identity, evse, reason)
        self._tell(lambda talk: talk.ended(session, reading, reason))
        self._tell_status(point)

    def unplug(self, evse: int) -> None:
        self.stop(evse, "EVDisconnected")
        point = self._point(evse)
        point.car = None
        self._tell_status(point)

    async def _drivers(self, point: Point) -> None:
        """Cars come, charge until they have what they want, and leave after a while."""
        pause = self._chance.uniform
        while True:
            await asyncio.sleep(pause(2, 60))
            if point.car or not point.available:
                continue
            self.plug_in(point.evse, any_car(self._chance))
            await asyncio.sleep(pause(1, 5))
            if not point.session:
                await self.hold_card(point.evse, self._chance.choice(self.settings.cards))
            await self._leave(point)

    async def _leave(self, point: Point) -> None:
        car = point.car
        while point.session and point.car is car and not point.car_is_done:  # noqa: ASYNC110
            await asyncio.sleep(1)
        await asyncio.sleep(self._chance.uniform(5, 60))
        if car and point.car is car:
            self.unplug(point.evse)

    async def _charge_cars(self) -> None:
        last = time.monotonic()
        while True:
            await asyncio.sleep(self.settings.meter_seconds)
            now = time.monotonic()
            for point in self.points:
                if point.session and point.car:
                    self._charge(point, point.session, now - last)
            last = now

    def _charge(self, point: Point, session: Session, seconds: float) -> None:
        assert point.car  # noqa: S101
        before = point.status
        energy = point.car.charge(seconds * self.settings.speed, self.settings.power_w)
        point.meter_wh += energy
        point.power_w = point.car.power(self.settings.power_w)
        if energy == 0 and before == point.status:
            return
        reading = self._read(point)
        self._tell(lambda talk: talk.measured(session, reading))
        if before != point.status:
            self._tell_status(point)

    def _read(self, point: Point) -> Reading:
        return Reading(
            datetime.now(UTC),
            round(point.meter_wh),
            round(point.power_w),
            round(point.car.soc, 1) if point.car else None,
            point.status,
        )

    def _point(self, evse: int) -> Point:
        return self.points[evse - 1]

    # What the server asks for. The answers are the words both versions of OCPP use.

    def remote_start(self, evse: int | None, card: str, remote_start_id: int | None = None) -> str:
        """Starts charging, and lets a car come if there is none."""
        free = [point for point in self.points if not point.session and point.available]
        point = next((point for point in free if evse in {None, point.evse}), None)
        if not point:
            return "Rejected"
        if not point.car:
            self.plug_in(point.evse, any_car(self._chance))
            self.start(point.evse, card, remote_start_id)
            self._do(self._leave(point))
        else:
            self.start(point.evse, card, remote_start_id)
        return "Accepted"

    def remote_stop(self, session_id: str) -> str:
        for point in self.points:
            if point.session and point.session.id == session_id:
                self.stop(point.evse, "Remote")
                return "Accepted"
        return "Rejected"

    def unlock(self, evse: int) -> bool:
        """Lets go of the cable. The driver takes it and leaves."""
        if not 1 <= evse <= len(self.points):
            return False
        if self._point(evse).car:
            self.unplug(evse)
        return True

    def set_available(self, evse: int | None, available: bool) -> str:
        """A charging point in use follows once the car is done."""
        points = [point for point in self.points if evse in {None, 0, point.evse}]
        if not points:
            return "Rejected"
        for point in points:
            point.available = available
            if not point.session:
                self._tell_status(point)
        return "Scheduled" if any(point.session for point in points) else "Accepted"

    def restart(self, at_once: bool) -> str:
        """Ends the sessions and the connection. Without at_once it waits for the cars."""
        if at_once:
            for point in self.points:
                self.stop(point.evse, "HardReset" if self._is_16 else "ImmediateReset")
        self._do(self._restart())
        return "Accepted"

    def _do(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._tasks.add(task)  # asyncio itself only keeps a weak reference
        task.add_done_callback(self._tasks.discard)

    @property
    def _is_16(self) -> bool:
        return self._version.subprotocol == "ocpp1.6"

    async def _restart(self) -> None:
        while self._outbox or any(point.session for point in self.points):  # noqa: ASYNC110
            await asyncio.sleep(0.2)
        await asyncio.sleep(0.5)  # the answer goes first
        if self._connection:
            log.info("%s: restarts", self.identity)
            await self._connection.close(1001, "restarting")
