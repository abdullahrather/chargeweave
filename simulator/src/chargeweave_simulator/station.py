"""A charging station: its charging points, the cars at them, and what it reports.

How it says so depends on the version of OCPP: see v16.py and v201.py.
"""

import asyncio
import base64
import logging
import random
import time
from abc import ABC, abstractmethod
from collections import Counter, deque
from collections.abc import Awaitable, Callable, Coroutine, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

from ocpp.charge_point import ChargePoint
from ocpp.exceptions import NotSupportedError, OCPPError
from websockets import ConnectionClosed, InvalidHandshake
from websockets.asyncio.client import ClientConnection, connect
from websockets.typing import Subprotocol

from chargeweave_simulator.car import LEAST_AMPS, VOLTS, Car, any_car
from chargeweave_simulator.certificates import Certificates
from chargeweave_simulator.clock import Clock

log = logging.getLogger(__name__)

# Seconds before connecting again. It doubles each time, up to a minute.
FIRST_WAIT = 1.0
# What a fast charger makes of what it takes from the grid.
FROM_GRID = 0.95
# How often a station that has been running for a while has read its meter before we came.
READ_EVERY = timedelta(minutes=15)
# How many seconds a guest who has paid waits for the station.
GUEST_WAITS = 60

# What can go wrong with new firmware: it is refused (only from OCPP 2.0.1 on), it doesn't arrive,
# it can't be installed, or the station starts with the old one again.
type BadUpdate = Literal["refused", "download", "install", "old"]

# Settings that the server may change, as they are in a new station. It keeps what it is told, but
# nothing it does depends on them.
CONFIGURATION = {"HeartbeatInterval": "300", "MeterValueSampleInterval": "60"}

type Status = Literal[
    "available",
    "preparing",
    "charging",
    "suspended_by_car",
    "suspended_by_station",
    "finishing",
    "reserved",
    "unavailable",
    "faulted",
]


@dataclass
class Settings:
    vendor: str = "Chargeweave"
    model: str = "Simulator"
    firmware: str = "1.0"
    bad_update: BadUpdate | None = None
    # How long each step of a firmware update takes.
    update_seconds: float = 5
    points: int = 2
    # What each charging point can give. Above 43 kW it is a fast charger, with direct current.
    power_w: float = 22_000
    outside_c: float = 15
    # Batteries fill this many times as fast as real ones.
    speed: float = 1
    meter_seconds: float = 10
    # Cars come and go by themselves.
    cars: bool = False
    # What their drivers hold to the station.
    cards: Sequence[str] = ("SIM-1", "SIM-2", "SIM-3")
    # Cars and trouble come this many times as fast.
    pace: float = 1
    # The connection breaks now and then.
    outages: bool = False
    # The share of messages whose answer doesn't arrive, so that the station repeats itself.
    lost_answers: float = 0
    # Until the server tells the time, and again little by little after that.
    wrong_clock: bool = False
    # Keeps every session, to compare it with what the server knows.
    record: bool = False
    # In place of what the server asks for.
    heartbeat_seconds: float | None = None
    # Told how long each answer took.
    answered: Callable[[str, float], None] | None = None
    # The unit it takes limits in. None if it can't keep any.
    limits_in: Literal["A", "W"] | None = "A"
    # Cars can give something back, from OCPP 2.1 on.
    both_ways: bool = False

    @property
    def dc(self) -> bool:
        return self.power_w > 43_000

    @property
    def phases(self) -> int:
        return 1 if self.power_w <= 7_400 else 3

    @property
    def amps(self) -> float:
        """The most that a charging point takes from each phase of the grid."""
        return self.power_w / (FROM_GRID if self.dc else 1) / self.phases / VOLTS

    def offer(self, car: Car, amps: float | None = None) -> float:
        """The power in watts for the car when it may take so many amps from each phase."""
        amps = self.amps if amps is None else min(amps, self.amps)
        if self.dc:
            return amps * self.phases * VOLTS * FROM_GRID
        if amps < LEAST_AMPS:
            return 0
        return amps * min(self.phases, car.model.phases) * VOLTS

    def taken(self, car: Car, power_w: float) -> tuple[float, ...]:
        """The amps that this power takes from each phase."""
        if self.dc:
            return (power_w / FROM_GRID / self.phases / VOLTS,) * self.phases
        used = min(self.phases, car.model.phases)
        return (power_w / used / VOLTS,) * used + (0.0,) * (self.phases - used)


@dataclass
class Visit:
    """A car that comes to a charging point, and when."""

    arrives: datetime
    leaves: datetime
    car: Car
    card: str
    # Has no card for the station, and pays with one of a bank.
    is_guest: bool = False


@dataclass(frozen=True)
class Span:
    """From when to when something is broken."""

    begins: datetime
    ends: datetime


@dataclass(frozen=True)
class Limit:
    """What the server lets a charging point take from each phase, and until when."""

    number: int
    amps: float
    until: datetime | None


@dataclass(frozen=True)
class Order:
    """What the car of a session should give back, and until when."""

    number: int
    session: str
    watts: float
    until: datetime
    # Without a connection it ends after so many seconds.
    most_offline: float


@dataclass(frozen=True)
class Reservation:
    """A charging point that is kept for a card."""

    number: int
    card: str
    until: datetime


@dataclass
class Session:
    """A car's charging session. The id is the station's in 2.0.1, and the server's in 1.6."""

    point: Point
    card: str
    id: str = field(default_factory=lambda: str(uuid4()))
    remote_start_id: int | None = None
    # The number of the reservation that it used.
    reservation: int | None = None
    # What was reported, in order.
    messages: int = 0
    readings: list[Reading] = field(default_factory=list)
    stop_reason: str | None = None


@dataclass
class Point:
    """A charging point with one cable."""

    evse: int
    meter_wh: float = 0
    power_w: float = 0
    # What its car has given back, and gives now.
    returned_wh: float = 0
    returned_w: float = 0
    order: Order | None = None
    available: bool = True
    faulted: bool = False
    car: Car | None = None
    session: Session | None = None
    has_charged: bool = False  # the car that is here
    # A limit leaves too little for the car.
    held_back: bool = False
    reserved: Reservation | None = None
    # By their level. The highest one counts, until it runs out.
    limits: dict[int, Limit] = field(default_factory=dict)
    # By time.monotonic(), up to when its car has been charged.
    charged_until: float = 0

    @property
    def car_is_done(self) -> bool:
        return self.car is not None and self.car.is_done

    @property
    def works(self) -> bool:
        return self.available and not self.faulted

    def takes(self, card: str) -> bool:
        """Whether it isn't kept for another card. Upper and lower case are the same in OCPP."""
        return self.reserved is None or self.reserved.card.upper() == card.upper()

    @property
    def status(self) -> Status:
        if self.session and self.car:
            if self.returned_w:
                return "charging"  # OCPP has no word of its own for it
            if self.car.is_done:
                return "suspended_by_car"
            return "suspended_by_station" if self.held_back else "charging"
        if self.faulted:
            return "faulted"
        if not self.available:
            return "unavailable"
        if not self.car:
            return "reserved" if self.reserved else "available"
        return "finishing" if self.has_charged else "preparing"


@dataclass(frozen=True)
class Reading:
    """What a charging point's meter and car said at one moment."""

    at: datetime
    energy_wh: int
    power_w: int
    # What it takes from each phase of the grid.
    amps: tuple[float, ...]
    soc: float | None
    status: Status
    # The how manieth message about its session this is for.
    number: int
    offline: bool
    # What the car has given back, and gives. None if it couldn't.
    returned_wh: int | None = None
    returned_w: int | None = None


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

    def take_limit(
        self, evse: int, number: int, profile: dict[str, Any], schedule: dict[str, Any]
    ) -> bool:
        """Takes a charging profile, which looks almost the same in both versions. Only limits that
        stay the same until they run out, for any car."""
        settings = self.station.settings
        if settings.limits_in is None:
            raise NotSupportedError
        periods = schedule["charging_schedule_period"]
        if (
            profile["charging_profile_purpose"] != "TxDefaultProfile"
            or schedule["charging_rate_unit"] != settings.limits_in
            or len(periods) != 1
        ):
            return False
        most = float(periods[0]["limit"])
        amps = most if settings.limits_in == "A" else most / settings.phases / VOLTS
        until = profile.get("valid_to")
        limit = Limit(number, amps, until and datetime.fromisoformat(until))
        return self.station.set_limit(evse, profile["stack_level"], limit)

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

    @abstractmethod
    async def reservation_expired(self, number: int) -> None: ...

    @abstractmethod
    async def updating(self, status: str, number: int | None) -> None:
        """Says how far it is with new firmware."""

    async def wants_certificate(self) -> None:
        """Asks for one that cars can check. 1.6 has nothing of this."""


class Station:
    def __init__(
        self,
        identity: str,
        settings: Settings,
        version: type[Talk],
        chance: random.Random | None = None,
        *,
        # Who comes to a charging point, in order. It may be without an end.
        visits: Callable[[int], Iterable[Visit]] | None = None,
        # When a charging point is broken, and when the station has no signal, both in order.
        faults: Callable[[int], Iterable[Span]] | None = None,
        silences: Iterable[Span] = (),
        # A car that is already here came no earlier.
        free_since: datetime | None = None,
        # What a guest at a charging point does to pay. Returns whether it worked.
        pay: Callable[[int], Awaitable[bool]] | None = None,
    ) -> None:
        self.identity = identity
        self.settings = settings
        self.points = [Point(evse) for evse in range(1, settings.points + 1)]
        self._version = version
        self._visits = visits
        self._faults = faults
        self._silences = silences
        self._free_since = free_since
        self._pay = pay
        self._chance = chance or random.Random()  # noqa: S311  # for cars, not for secrets
        self.clock = Clock()
        if settings.wrong_clock:
            drift = self._chance.uniform(-0.01, 0.01) * settings.pace
            self.clock = Clock(self._chance.uniform(-120, 120), drift)
        # The cards the server gave it for when it can't be asked, and until when they are good.
        self.card_list: dict[str, datetime | None] = {}
        self.card_list_number = 0
        self.card_list_on = False
        self.firmware = settings.firmware
        self.configuration = dict(CONFIGURATION)
        # The cards whose cars may give something back.
        self.both_ways: set[str] = set()
        # For Plug and Charge.
        self.certificates = Certificates()
        self.sessions: list[Session] = []
        self.troubles: Counter[str] = Counter()
        # What the server has to know, in order. It stays here until the server has answered.
        self._outbox: deque[Callable[[Talk], Awaitable[None]]] = deque()
        self._news = asyncio.Event()
        self._connection: ClientConnection | None = None
        # Since when it has none, by time.monotonic().
        self._offline_since = time.monotonic()
        self._line = asyncio.Event()
        self._line.set()
        self._life: list[asyncio.Task[None]] = []
        self._is_closing = False
        self._tasks: set[asyncio.Task[None]] = set()

    # The connection

    async def run(self, address: str, password: str) -> None:
        """Runs the station until it is cancelled. It connects again when the connection is lost."""
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self._charge_cars())
            if self.settings.cars:
                self._life += [tasks.create_task(self._drivers(point)) for point in self.points]
            if self._visits:
                self._life += [
                    tasks.create_task(self._visitors(point, self._visits(point.evse)))
                    for point in self.points
                ]
            if self._faults:
                self._life += [
                    tasks.create_task(self._break_down(point, self._faults(point.evse)))
                    for point in self.points
                ]
            self._life.append(tasks.create_task(self._lose_signal(self._silences)))
            if self.settings.outages:
                self._life.append(tasks.create_task(self._outages()))
            wait = FIRST_WAIT
            while True:
                await self._line.wait()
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

    async def lose_connection(self, seconds: float) -> None:
        """As if somebody pulled the network cable: nobody says goodbye."""
        self._line.clear()
        if self._connection:
            log.info("%s: no network for %.0f s", self.identity, seconds)
            self._connection.transport.abort()
        await asyncio.sleep(seconds)
        self._line.set()

    async def _lose_signal(self, silences: Iterable[Span]) -> None:
        for silence in silences:
            seconds = await _begun(silence)
            if seconds > 0:
                self.troubles["times without a signal"] += 1
                await self.lose_connection(seconds)

    async def _break_down(self, point: Point, faults: Iterable[Span]) -> None:
        """A fault ends the session. The car stays until its driver comes back."""
        for fault in faults:
            seconds = await _begun(fault)
            if seconds <= 0:
                continue
            self.troubles["faults"] += 1
            point.faulted = True
            self.stop(point.evse, "Other")
            self._tell_status(point)
            await asyncio.sleep(seconds)
            point.faulted = False
            self._tell_status(point)

    async def _outages(self) -> None:
        while True:
            await asyncio.sleep(self._chance.uniform(60, 300) / self.settings.pace)
            self.troubles["outages"] += 1
            await self.lose_connection(self._chance.uniform(10, 90) / self.settings.pace)

    async def come_to_rest(self) -> None:
        """No more cars and no more trouble. Returns when the server has answered everything."""
        self._is_closing = True
        for task in self._life:
            task.cancel()
        self._line.set()
        for point in self.points:
            if point.car:
                self.unplug(point.evse)
        while self._outbox:  # noqa: ASYNC110
            await asyncio.sleep(0.1)

    @property
    def is_connected(self) -> bool:
        return self._connection is not None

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
            self._connection, self._offline_since = None, time.monotonic()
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
                    if self._chance.random() < self.settings.lost_answers:
                        # The answer got lost on the way.
                        self.troubles["repeated messages"] += 1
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

    def start(
        self,
        evse: int,
        card: str,
        remote_start_id: int | None = None,
        ago: timedelta = timedelta(),
    ) -> None:
        point = self._point(evse)
        session = point.session = Session(point, card, remote_start_id=remote_start_id)
        if point.reserved:
            session.reservation, point.reserved = point.reserved.number, None
        point.charged_until = time.monotonic()
        self._set_power(point)
        if self.settings.record:
            self.sessions.append(session)
        reading = self._read(point, session, ago)
        if reading.offline:
            self.troubles["starts without a connection"] += 1
        log.info("%s: charging point %d starts charging", self.identity, evse)

        async def tell(talk: Talk) -> None:
            if not await talk.started(session, reading) and point.session is session:
                self._refused(card)
                self.stop(evse, "DeAuthorized")

        self._tell(tell)
        self._tell_status(point)

    async def hold_card(self, evse: int, card: str) -> bool:
        """Starts charging if the server accepts the card, or the list if it can't be asked."""
        if self._connection:
            verdict = asyncio.get_running_loop().create_future()

            async def ask(talk: Talk) -> None:
                accepted = await talk.authorised(card)
                if not verdict.done():
                    verdict.set_result(accepted)

            self._tell(ask)
            accepted = await verdict
        else:
            accepted = self._is_listed(card)
        if not accepted:
            self._refused(card)
            return False
        point = self._point(evse)
        if point.session or not point.car or point.faulted or not point.takes(card):
            return False
        self.start(evse, card)
        return True

    def _is_listed(self, card: str) -> bool:
        if not self.card_list_on or card.upper() not in self.card_list:
            return False
        good_until = self.card_list[card.upper()]
        return good_until is None or good_until > self.clock.now()

    def _refused(self, card: str) -> None:
        log.warning("%s: card %s was refused. The server has to know it.", self.identity, card)

    def stop(self, evse: int, reason: str) -> None:
        point = self._point(evse)
        session = point.session
        if not session:
            return
        point.session = None
        point.has_charged = True
        self._set_power(point)
        session.stop_reason = reason
        reading = self._read(point, session)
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
        while True:
            await self._pause(2, 60)
            # The one that it is kept for comes, or nobody.
            cards = [card for card in self.settings.cards if point.takes(card)]
            if point.car or not point.works or not cards:
                continue
            self.plug_in(point.evse, any_car(self._chance, self.settings.outside_c))
            await self._pause(1, 5)
            if not point.session:
                await self.hold_card(point.evse, self._chance.choice(cards))
            await self._leave(point)

    async def _visitors(self, point: Point, visits: Iterable[Visit]) -> None:
        """Cars come and leave when the visits say so."""
        for visit in visits:
            now = datetime.now(UTC)
            if visit.leaves <= now:
                continue
            if visit.arrives < now:
                self._be_here(point, visit, now)
            else:
                await asyncio.sleep((visit.arrives - now).total_seconds())
                if point.car or not point.works or not point.takes(visit.card):
                    continue  # and drives on
                self.plug_in(point.evse, visit.car)
                await self._pause(5, 30)
                if visit.is_guest and self._pay:
                    if not await self._come_as_guest(point, visit.car):
                        continue  # and looks for another station
                elif not point.session:
                    await self.hold_card(point.evse, visit.card)
            await asyncio.sleep((visit.leaves - datetime.now(UTC)).total_seconds())
            if point.car is visit.car:
                self.unplug(point.evse)

    async def _come_as_guest(self, point: Point, car: Car) -> bool:
        """Pays, and waits until the server has the station start."""
        assert self._pay  # noqa: S101
        waited = 0
        if await self._pay(point.evse):
            while not point.session and point.car is car and waited < GUEST_WAITS:
                await asyncio.sleep(1)
                waited += 1
            if point.session:
                self.troubles["guests who paid and charged"] += 1
                return True
        self.troubles["guests who drove on"] += 1
        if point.car is car:
            self.unplug(point.evse)
        return False

    def _be_here(self, point: Point, visit: Visit, now: datetime) -> None:
        """The car came before the station was started here. The server hears of it late."""
        arrived = min(max(visit.arrives, self._free_since or visit.arrives), now)
        point.car = visit.car
        self.start(point.evse, visit.card, ago=now - arrived)
        while arrived < now and (session := point.session):
            step = min(READ_EVERY, now - arrived)
            arrived += step
            self._charge(point, session, step.total_seconds(), now - arrived)

    async def _pause(self, least: float, most: float) -> None:
        await asyncio.sleep(self._chance.uniform(least, most) / self.settings.pace)

    async def _leave(self, point: Point) -> None:
        car = point.car
        while point.session and point.car is car and not point.car_is_done:  # noqa: ASYNC110
            await asyncio.sleep(1 / self.settings.pace)
        await self._pause(5, 60)
        if car and point.car is car:
            self.unplug(point.evse)

    async def _charge_cars(self) -> None:
        while True:
            await asyncio.sleep(self.settings.meter_seconds)
            for point in self.points:
                self._charge_until_now(point)

    def _charge_until_now(self, point: Point) -> None:
        now = time.monotonic()
        if point.session and point.car:
            self._charge(point, point.session, now - point.charged_until)
        point.charged_until = now

    def _charge(
        self, point: Point, session: Session, seconds: float, ago: timedelta = timedelta()
    ) -> None:
        assert point.car  # noqa: S101
        before = point.status
        if asked := self._asked_back(point):
            energy = point.car.give(seconds * self.settings.speed, asked, dc=self.settings.dc)
            point.returned_wh += energy
            self._set_power(point)
            self._tell_reading(point, session, before, ago)
            return
        energy = point.car.charge(
            seconds * self.settings.speed,
            self.settings.offer(point.car, self._limit(point)),
            dc=self.settings.dc,
            outside_c=self.settings.outside_c,
        )
        point.meter_wh += energy
        self._set_power(point)
        if energy > 0 or before != point.status:
            self._tell_reading(point, session, before, ago)

    def _tell_reading(
        self, point: Point, session: Session, before: Status, ago: timedelta = timedelta()
    ) -> None:
        reading = self._read(point, session, ago)
        self._tell(lambda talk: talk.measured(session, reading))
        if before != point.status:
            self._tell_status(point)

    def _set_power(self, point: Point) -> None:
        """What the car takes from now on."""
        point.held_back, point.power_w, point.returned_w = False, 0, 0
        if point.car and (asked := self._asked_back(point)):
            point.returned_w = point.car.gives(asked, dc=self.settings.dc)
        elif point.session and point.car:
            offered = self.settings.offer(point.car, self._limit(point))
            point.held_back = offered == 0
            point.power_w = point.car.power(offered, dc=self.settings.dc)

    def amps(self, point: Point) -> tuple[float, ...]:
        """What the charging point takes from each phase at this moment."""
        if not point.session or not point.car or self._asked_back(point):
            return (0.0,) * self.settings.phases
        offered = self.settings.offer(point.car, self._limit(point))
        return self.settings.taken(point.car, point.car.power(offered, dc=self.settings.dc))

    # Limits

    def _limit(self, point: Point) -> float | None:
        """The most it may take from each phase. None if nobody set a limit."""
        now = self.clock.now()
        good = [
            level for level, one in point.limits.items() if one.until is None or one.until > now
        ]
        return point.limits[max(good)].amps if good else None

    def set_limit(self, evse: int, level: int, limit: Limit) -> bool:
        if not 1 <= evse <= len(self.points):
            return False
        point = self._point(evse)
        self._change_limits(point, point.limits | {level: limit})
        return True

    def set_order(self, evse: int, order: Order) -> bool:
        """Whether the car there can give something back, and will from now on."""
        if not self.settings.both_ways or not 1 <= evse <= len(self.points):
            return False
        point = self._point(evse)
        if point.session is None or point.session.id != order.session:
            return False
        self._change_order(point, order)
        return True

    def forget_order(self, number: int) -> bool:
        for point in self.points:
            if point.order and point.order.number == number:
                self._change_order(point, None)
                return True
        return False

    def _change_order(self, point: Point, order: Order | None) -> None:
        # Until now the old one counted.
        self._charge_until_now(point)
        status = point.status
        point.order = order
        self._set_power(point)
        if point.session:
            self._tell_reading(point, point.session, status)

    def _asked_back(self, point: Point) -> float:
        """The watts that its car should give back now."""
        order = point.order
        if not order or not point.session or order.session != point.session.id:
            return 0
        away = time.monotonic() - self._offline_since
        heard = self._connection is not None or away < order.most_offline
        return order.watts if heard and order.until > self.clock.now() else 0

    def forget_limit(self, number: int) -> bool:
        for point in self.points:
            left = {level: one for level, one in point.limits.items() if one.number != number}
            if left != point.limits:
                self._change_limits(point, left)
                return True
        return False

    def _change_limits(self, point: Point, limits: dict[int, Limit]) -> None:
        before, amps = point.limits, self._limit(point)
        point.limits = limits
        if self._limit(point) == amps:
            return
        # Until now the old ones counted.
        point.limits = before
        self._charge_until_now(point)
        point.limits = limits
        status = point.status
        self._set_power(point)
        if point.session:
            self._tell_reading(point, point.session, status)

    def _read(self, point: Point, session: Session, ago: timedelta = timedelta()) -> Reading:
        reading = Reading(
            self.clock.now() - ago,
            round(point.meter_wh),
            round(point.power_w),
            tuple(round(amps, 1) for amps in self.amps(point)),
            round(point.car.soc, 1) if point.car else None,
            point.status,
            session.messages,
            offline=self._connection is None,
            returned_wh=round(point.returned_wh) if self.settings.both_ways else None,
            returned_w=round(point.returned_w) if self.settings.both_ways else None,
        )
        session.messages += 1
        if self.settings.record:
            session.readings.append(reading)
        return reading

    def _point(self, evse: int) -> Point:
        return self.points[evse - 1]

    # What the server asks for. The answers are the words both versions of OCPP use.

    def remote_start(self, evse: int | None, card: str, remote_start_id: int | None = None) -> str:
        """Starts charging, and lets a car come if there is none."""
        if self._is_closing:
            # A car that came now would never leave.
            return "Rejected"
        free = [
            point
            for point in self.points
            if not point.session and point.works and point.takes(card)
        ]
        point = next((point for point in free if evse in {None, point.evse}), None)
        if not point:
            return "Rejected"
        if not point.car:
            self.plug_in(point.evse, any_car(self._chance, self.settings.outside_c))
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

    def reserve(self, evse: int | None, reservation: Reservation) -> str:
        """Keeps a charging point for a card. The same number again replaces the one before."""
        if evse is None or not 1 <= evse <= len(self.points):
            return "Rejected"
        point = self._point(evse)
        if point.faulted:
            return "Faulted"
        if not point.available:
            return "Unavailable"
        other = point.reserved and point.reserved.number != reservation.number
        if point.car or point.session or other:
            return "Occupied"
        point.reserved = reservation
        self._tell_status(point)
        self._do(self._expire(point, reservation))
        return "Accepted"

    async def _expire(self, point: Point, reservation: Reservation) -> None:
        await asyncio.sleep(max((reservation.until - self.clock.now()).total_seconds(), 0))
        if point.reserved is reservation:
            point.reserved = None
            self._tell(lambda talk: talk.reservation_expired(reservation.number))
            self._tell_status(point)

    def cancel_reservation(self, number: int) -> str:
        for point in self.points:
            if point.reserved and point.reserved.number == number:
                point.reserved = None
                self._tell_status(point)
                return "Accepted"
        return "Rejected"

    def take_card_list(
        self, number: int, cards: dict[str, datetime | None], *, full: bool
    ) -> Literal["Accepted", "VersionMismatch"]:
        """Cards that may charge while the server can't be asked."""
        if not full and number <= self.card_list_number:
            return "VersionMismatch"
        if full:
            self.card_list = {}
        self.card_list |= cards
        self.card_list_number = number
        return "Accepted"

    def restart(self, at_once: bool) -> str:
        """Ends the sessions and the connection. Without at_once it waits for the cars."""
        if at_once:
            for point in self.points:
                self.stop(point.evse, "HardReset" if self.is_16 else "ImmediateReset")
        self._do(self._restart())
        return "Accepted"

    def update(self, address: str, number: int | None = None) -> str:
        """Pretends to get new firmware from there and installs it. Its version is what comes after
        the last hyphen of the file's name, such as 1.1 in simulator-1.1.bin."""
        if self.settings.bad_update == "refused" and not self.is_16:
            return "Rejected"
        self._do(self._update(address, number))
        return "Accepted"

    def ask_for_certificate(self) -> None:
        self._tell(lambda talk: talk.wants_certificate())

    async def _update(self, address: str, number: int | None) -> None:
        def say(status: str) -> None:
            self._tell(lambda talk: talk.updating(status, number))

        bad = self.settings.bad_update
        for status in ("Downloading", "Downloaded", "Installing"):
            await asyncio.sleep(self.settings.update_seconds)
            if (bad, status) == ("download", "Downloaded"):
                return say("DownloadFailed")
            say(status)
        await asyncio.sleep(self.settings.update_seconds)
        if bad == "install":
            return say("InstallationFailed")
        say("Installed")
        # Nobody's charging is cut short.
        while any(point.session for point in self.points):  # noqa: ASYNC110
            await asyncio.sleep(0.2)
        if bad != "old":
            self.firmware = address.rsplit("/", 1)[-1].rsplit(".", 1)[0].rsplit("-", 1)[-1]
            # As it happens with real ones.
            self.configuration = dict(CONFIGURATION)
        await self._restart()

    def _do(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._tasks.add(task)  # asyncio itself only keeps a weak reference
        task.add_done_callback(self._tasks.discard)

    @property
    def is_16(self) -> bool:
        return self._version.subprotocol == "ocpp1.6"

    async def _restart(self) -> None:
        while self._outbox or any(point.session for point in self.points):  # noqa: ASYNC110
            await asyncio.sleep(0.2)
        await asyncio.sleep(0.5)  # the answer goes first
        if self._connection:
            log.info("%s: restarts", self.identity)
            await self._connection.close(1001, "restarting")


async def _begun(span: Span) -> float:
    """Waits until it begins. Returns for how many seconds more it lasts."""
    await asyncio.sleep(max(0, (span.begins - datetime.now(UTC)).total_seconds()))
    return (span.ends - datetime.now(UTC)).total_seconds()
