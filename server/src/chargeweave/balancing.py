"""Load management: keeps asking the stations of each site for the right limits.

What to ask for is worked out in planning.py from what is in the database. So any server can do it
for any site, one after the other, and one that stops leaves nothing behind.
"""

import asyncio
import contextlib
import logging
import math
import time
from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import cast
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave import watching
from chargeweave.batteries import allow, batteries_at, may_take
from chargeweave.building import PHASES, RECENT, buildings, last_measured, own_phases
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.inventory import is_online
from chargeweave.limits import UNLIMITED, Kind, Limit, ask
from chargeweave.models import (
    Battery,
    ChargingLimit,
    ChargingPlan,
    ChargingSession,
    Circuit,
    Connector,
    PowerReason,
    Station,
)
from chargeweave.optimising import VOLTS
from chargeweave.planning import MARGIN, Now, Point, Want, is_reliable, plan
from chargeweave.reasons import Why, why
from chargeweave.returning import (
    KEPT,
    Giver,
    ask_back,
    gives,
    is_news,
    may_ask,
    orders_at,
    share_returns,
)
from chargeweave.sharing import LEAST, Phase
from chargeweave.sharing import Circuit as Fuse
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

# All sites are looked at this often, in seconds, also if nobody has heard of anything.
EVERY = 30.0
# Those without cars, where every station has agreed to what it was asked for, only this often.
EVERY_QUIET = 300.0
AT_ONCE = 4
# How long to wait, in seconds, when another server is looking at the site.
TRY_AGAIN = 0.5

# A station that takes longer to answer isn't counted on, but is asked again after a while.
PATIENCE = timedelta(seconds=35)
ASK_AGAIN = timedelta(minutes=2)
# One that refused may have been set up better in the meantime.
AFTER_REFUSAL = timedelta(minutes=10)
# A meter reading this long after a limit was agreed to shows what the car makes of it.
SETTLED = timedelta(seconds=10)
# A station that takes this many amps more than it agreed to doesn't keep limits.
IGNORES = 3
# What a car may take is written down for no less than this. What changes sooner replaces it.
AT_LEAST = timedelta(minutes=1)
# A car that takes less than this share of what it may couldn't use more either.
CLEARLY = Decimal("0.8")

type Place = tuple[UUID, UUID]
type Limits = dict[Kind, ChargingLimit]


class Balancer:
    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions
        # Where each station is, and when to look at each site next.
        self._sites: dict[UUID, Place] = {}
        self._next: dict[Place, float] = {}
        self._rewired = True
        self._found = -math.inf
        # What to look at first and after that, in the order it was heard of.
        self._urgent: dict[Place, None] = {}
        self._due: dict[Place, None] = {}
        self._looking: set[Place] = set()
        self._news = asyncio.Event()

    def hear_of_stations(self, names: str) -> None:
        """Something happened at these stations, as in changes.py."""
        for name in names.split():
            if site := self._sites.get(UUID(name.partition(":")[2])):
                self._due[site] = None
                self._news.set()

    def hear_of_site(self, names: str) -> None:
        """A building takes more, or a circuit has changed: the cars may have to make room."""
        organisation_id, site_id, *more = names.split()
        self._rewired |= "rewired" in more
        self._hurry((UUID(organisation_id), UUID(site_id)))

    def _hurry(self, site: Place) -> None:
        self._urgent[site] = None
        self._news.set()

    async def run(self) -> None:
        while True:
            try:
                self._news.clear()
                if self._must_find_stations():
                    self._rewired, self._found = False, time.monotonic()
                    await self._find_stations()
                async with asyncio.TaskGroup() as group:
                    for _ in range(AT_ONCE):
                        group.create_task(self._look_at_sites())
            except UNREACHABLE as error:
                log.error("power was not shared, trying again: %r", error)
                self._rewired = True
                await asyncio.sleep(1)
            except Exception:  # whatever it was, it must go on
                log.exception("power was not shared, trying again")
                self._rewired = True
                await asyncio.sleep(1)
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(1):
                    await self._news.wait()

    async def _find_stations(self) -> None:
        async with self._sessions.begin() as db:
            found = await db.execute(
                text("SELECT organisation_id, site_id, station_id FROM stations_to_balance()")
            )
            self._sites = {row.station_id: (row.organisation_id, row.site_id) for row in found}
        self._next = {site: self._next.get(site, -math.inf) for site in set(self._sites.values())}

    def _must_find_stations(self) -> bool:
        return self._rewired or time.monotonic() - self._found >= EVERY

    async def _look_at_sites(self) -> None:
        while not self._must_find_stations() and (site := self._take()):
            organisation_id, site_id = site
            self._looking.add(site)
            began = time.monotonic()
            try:
                with watching.span("share power") as span:
                    span.set_attribute("site.id", str(site_id))
                    quiet = await self.balance(organisation_id, site_id)
            except Exception:  # one site must not stop the others
                log.exception("the power of site %s was not shared", site_id)
                quiet = False
            finally:
                self._looking.discard(site)
                watching.sharing_seconds.record(time.monotonic() - began)
            if site in self._next:
                self._next[site] = time.monotonic() + (EVERY_QUIET if quiet else EVERY)

    def _take(self) -> Place | None:
        """The site to look at now. When there is too much to do, the regular looks wait."""
        now = time.monotonic()
        late = max((now - at for at in self._next.values() if at > -math.inf), default=0)
        watching.sharing_late.set(max(late, 0))
        overdue = sorted((at, site) for site, at in self._next.items() if now >= at)
        for site in (*self._urgent, *self._due, *(site for _, site in overdue)):
            # Something may have happened since that look began, so it stays for the next one.
            if site not in self._looking:
                self._urgent.pop(site, None)
                self._due.pop(site, None)
                return site
        return None

    async def balance(self, organisation_id: UUID, site_id: UUID) -> bool:
        """Asks for what is needed now. Whether nothing is going on there."""
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            # Several servers may look, but not at the same site at once.
            key = func.hashtextextended(f"power {site_id}", 0)
            lock = select(func.pg_try_advisory_xact_lock(key), func.now())
            alone, now = (await db.execute(lock)).one()
            if not alone:
                # It may have looked before what happened now.
                again = (organisation_id, site_id)
                asyncio.get_running_loop().call_later(TRY_AGAIN, self._hurry, again)
                return False
            circuits = (
                await db.scalars(
                    select(Circuit).where(
                        Circuit.organisation_id == organisation_id, Circuit.site_id == site_id
                    )
                )
            ).all()
            building = await buildings(db, circuits)
            fuses: dict[Hashable, Fuse] = {c.id: Fuse(c.amps, c.parent_id) for c in circuits}
            stations = (
                await db.scalars(
                    select(Station)
                    .where(Station.organisation_id == organisation_id, Station.site_id == site_id)
                    .order_by(Station.id)
                )
            ).all()
            sessions = await running_sessions(db, [station.id for station in stations])
            plans = await current_plans(db, [session.id for session in sessions.values()], now)
            points = await _points(db, stations, sessions, plans, now)
            # No battery is told anything meanwhile.
            batteries = await batteries_at(db, organisation_id, site_id, lock=True)
            others = [*building.now, *(may_take(battery, now) for battery in batteries)]
            asks = plan(fuses, others, points, now.timestamp(), building.at_most)
            for wanted in asks:
                station_id, evse = wanted.point
                until = None if wanted.until is None else datetime.fromtimestamp(wanted.until, UTC)
                kind: Kind = "fallback" if until is None else "now"
                await ask(db, organisation_id, station_id, Limit(evse, kind, wanted.amps, until))
            allow(batteries, fuses, building.now, points, now, settled=not asks)
            back = await _have_cars_give(
                db, circuits, fuses, sessions, plans, points, batteries, now
            )
            planned = {
                (station_id, evse): plans[session.id].amps if session.id in plans else None
                for (station_id, evse), session in sessions.items()
                if evse is not None
            }
            try:
                reasons = why(fuses, others, points, planned, now.timestamp())
                reasons |= {place: Why("gives", amps) for place, amps in back.items() if amps}
                async with db.begin_nested():
                    await _remember(db, stations, circuits, sessions, reasons, now)
            except Exception:  # sharing the power matters more than explaining it
                log.exception("nobody will know why the cars of site %s got their power", site_id)
            return (
                not asks
                and not batteries
                and not back
                and all(
                    point.listens
                    and point.want is None
                    and not point.maybe_fallback + point.maybe_now
                    for point in points.values()
                )
            )


async def _have_cars_give(
    db: AsyncSession,
    circuits: Sequence[Circuit],
    fuses: Mapping[Hashable, Fuse],
    sessions: Mapping[tuple[UUID, int | None], ChargingSession],
    plans: Mapping[UUID, ChargingPlan],
    points: Mapping[tuple[UUID, int], Point],
    batteries: Iterable[Battery],
    now: datetime,
) -> dict[tuple[UUID, int], int]:
    """Asks the cars that should give something back for as much as the site can use. Returns the
    amps for each that gives or should."""
    orders = await orders_at(db, [session.id for session in sessions.values()])
    givers = {}
    for (station_id, evse), session in sessions.items():
        point = points.get((station_id, evse or 0))
        order, planned = orders.get(session.id), plans.get(session.id)
        may = gives(order, now)
        wanted = planned.returns if planned else 0
        if point is None or evse is None or not (is_reliable(point) and may_ask(order, now)):
            wanted = 0
        if point is None or evse is None:
            if order and is_news(order, 0, now):
                await ask_back(db, session, 0, 0, now)
        elif may or wanted:
            phases = point.phases
            if planned:
                phases = frozenset(phase for phase in PHASES if phase in planned.car_phases)
            givers[station_id, evse] = Giver(point.circuit, phases, wanted, may)
    if not givers:
        return {}

    # Only what is measured counts. Cars that are to stop now soon take nothing any more.
    watts = -float(KEPT)
    for (station_id, evse), session in sessions.items():
        point = points.get((station_id, evse or 0))
        recent = session.measured_at and now - session.measured_at < RECENT
        if (station_id, evse) not in givers and recent and point and point.want:
            watts += _watts(session)
    measured = await last_measured(db, [one.id for one in circuits if one.building_amps])
    watts += sum(sum(one.amps) * VOLTS for one in measured.values() if now - one.at < RECENT)
    for battery in batteries:
        if battery.reported_at and now - battery.reported_at < RECENT:
            watts += min(battery.watts or 0, 0)

    share = share_returns(fuses, givers, watts)
    for place, amps in share.items():
        session = sessions[place]
        if is_news(orders.get(session.id), amps, now):
            await ask_back(db, session, amps, amps * givers[place].watts, now)
    return share


def _watts(session: ChargingSession) -> float:
    if session.power_w is not None:
        return float(session.power_w)
    return float(sum(session.amps or ())) * VOLTS


async def _points(
    db: AsyncSession,
    stations: Sequence[Station],
    sessions: Mapping[tuple[UUID, int | None], ChargingSession],
    plans: Mapping[UUID, ChargingPlan],
    now: datetime,
) -> dict[tuple[UUID, int], Point]:
    """The charging points of the site that hang on a circuit. Others are told to forget their
    limits."""
    evses: defaultdict[UUID, set[int]] = defaultdict(set)
    ids = [station.id for station in stations]
    limits = await known_limits(db, ids)
    for station_id, evse in limits:
        evses[station_id].add(evse)
    done = set()
    for connector in await db.scalars(select(Connector).where(Connector.station_id.in_(ids))):
        if connector.evse > 0:
            evses[connector.station_id].add(connector.evse)
            if connector.status == "suspended_by_car":
                done.add((connector.station_id, connector.evse))

    points = {}
    for station in stations:
        # One that never said what it has got has at least one.
        for evse in sorted(evses[station.id] or {1}):
            place = (station.id, evse)
            known = limits.get(place, {})
            if station.circuit_id is None:
                await _forget(db, known.values(), now)
                continue
            session = sessions.get(place)
            point = _point(station, known, now)
            if session:
                point = _with_car(point, session, known, now, done=place in done)
                if session.id in plans:
                    point = _as_planned(point, plans[session.id])
            points[place] = point
    return points


async def _remember(
    db: AsyncSession,
    stations: Iterable[Station],
    circuits: Iterable[Circuit],
    sessions: Mapping[tuple[UUID, int | None], ChargingSession],
    reasons: Mapping[tuple[UUID, int], Why],
    now: datetime,
) -> None:
    """Writes down what each car may take and why, if that has changed."""
    wired = {station.id: station for station in stations}
    names = {circuit.id: circuit.name for circuit in circuits}
    last = {
        one.session_id: one
        for one in await db.scalars(
            select(PowerReason)
            .where(PowerReason.session_id.in_([session.id for session in sessions.values()]))
            .ext(distinct_on(PowerReason.session_id))
            .order_by(PowerReason.session_id, PowerReason.at.desc())
        )
    }
    for place, session in sessions.items():
        station, before = wired[place[0]], last.get(session.id)
        reason = reasons.get((place[0], place[1] or 0))
        if reason is None:
            if station.circuit_id or before is None:
                continue
            reason = Why("free", None)
        # What is left flows for lamps and heating, not into the battery.
        used = sum(amps > 1 for amps in session.amps or ())
        phases = used or (before.phases if before else len(own_phases(station)))
        if reason.reason != "gives" and reason.amps and _takes_less(session, reason.amps * phases):
            reason = Why("car", reason.amps, comes_first=reason.comes_first)
        now_so = {
            "reason": reason.reason,
            "amps": reason.amps,
            "phases": phases,
            "circuit": names.get(cast(UUID, reason.circuit)),
            "cars": reason.cars,
            "comes_first": reason.comes_first,
            "first": reason.first,
        }
        if before and all(getattr(before, name) == value for name, value in now_so.items()):
            continue
        if before is None or now - before.at >= AT_LEAST:
            before = PowerReason(
                session_id=session.id, organisation_id=session.organisation_id, at=now
            )
            db.add(before)
        for name, value in now_so.items():
            setattr(before, name, value)
        before.others = reason.others


def _takes_less(session: ChargingSession, amps: int) -> bool:
    """Whether the car takes clearly less than these amps of all phases, where the station only
    says how much power it takes. Otherwise `needs` has found out already."""
    if session.amps or session.power_w is None:
        return False
    return session.power_w < CLEARLY * VOLTS * amps


async def known_limits(
    db: AsyncSession, stations: Iterable[UUID]
) -> dict[tuple[UUID, int], Limits]:
    """What each charging point agreed to and is asked for, by the kind of limit."""
    found: defaultdict[tuple[UUID, int], Limits] = defaultdict(dict)
    query = select(ChargingLimit).where(ChargingLimit.station_id.in_(list(stations)))
    for limit in await db.scalars(query):
        found[limit.station_id, limit.evse][cast(Kind, limit.kind)] = limit
    return dict(found)


async def running_sessions(
    db: AsyncSession, stations: Iterable[UUID]
) -> dict[tuple[UUID, int | None], ChargingSession]:
    query = select(ChargingSession).where(
        ChargingSession.station_id.in_(list(stations)),
        ChargingSession.ended_at.is_(None),
        ChargingSession.abandoned.is_(False),
    )
    return {(session.station_id, session.evse): session for session in await db.scalars(query)}


async def current_plans(
    db: AsyncSession, sessions: Iterable[UUID], now: datetime
) -> dict[UUID, ChargingPlan]:
    """The plans that count, by session. waiting.py makes them."""
    query = select(ChargingPlan).where(
        ChargingPlan.session_id.in_(list(sessions)), ChargingPlan.until > now
    )
    return {plan.session_id: plan for plan in await db.scalars(query)}


def ignores(session: ChargingSession, limits: Limits) -> bool:
    """Whether the car took more than the limit that counted when its meter was read."""
    if not session.amps or not session.measured_at:
        return False
    at, limit, since = session.measured_at, limits.get("now"), None
    margin = timedelta(seconds=MARGIN)
    if limit and limit.until and at <= limit.until + margin:
        if at > limit.until - margin:  # it may go by this one or by the fallback
            return False
    else:
        since, limit = limit and limit.until, limits.get("fallback")
    if limit is None or limit.amps is None or limit.answered_at is None:
        return False
    settled = max(since or limit.answered_at, limit.answered_at) + margin
    may = max(limit.amps, _may_have_heard(limits, at - margin))
    return at > settled and max(session.amps) > may + IGNORES


def _may_have_heard(limits: Limits, at: datetime) -> int:
    """The most that the station was asked for without an answer. It counts with that already."""
    amps = [0]
    if fallback := limits.get("fallback"):
        amps.append(fallback.doubt_amps or 0)
        if fallback.asked_at:
            amps.append(UNLIMITED if fallback.asked_amps is None else fallback.asked_amps)
    if limit := limits.get("now"):
        asked, doubt = (limit.asked_amps, limit.asked_until), (limit.doubt_amps, limit.doubt_until)
        amps += [amount for amount, until in (asked, doubt) if amount and until and until > at]
    return max(amps)


async def _forget(db: AsyncSession, limits: Iterable[ChargingLimit], now: datetime) -> None:
    for limit in limits:
        if limit.asked_at is None or limit.asked_amps is not None or _is_old(limit, now):
            nothing = Limit(limit.evse, cast(Kind, limit.kind), 0)
            await ask(db, limit.organisation_id, limit.station_id, nothing, forget=True)


def _is_old(limit: ChargingLimit, now: datetime) -> bool:
    return limit.asked_at is not None and now - limit.asked_at >= ASK_AGAIN


def _point(station: Station, known: Limits, now: datetime) -> Point:
    assert station.amps and station.phases  # noqa: S101  # the table wants them with the circuit
    phases = frozenset(cast(Phase, station.phases[i : i + 2]) for i in range(0, 6, 2)) - {""}
    point = Point(
        station.circuit_id,
        phases,
        station.amps,
        listens=is_online(station) and all(_listens(limit, now) for limit in known.values()),
    )
    if fallback := known.get("fallback"):
        point = replace(
            point,
            fallback=fallback.amps,
            maybe_fallback=tuple(
                UNLIMITED if amps is None else amps
                for amps, is_real in (
                    (fallback.asked_amps, fallback.asked_at),
                    (fallback.doubt_amps, fallback.doubt_amps is not None),
                )
                if is_real
            ),
            asked_fallback=None if _is_old(fallback, now) else fallback.asked_amps,
        )
    if limit := known.get("now"):
        asked = _until(limit.asked_amps, limit.asked_until)
        doubt = _until(limit.doubt_amps, limit.doubt_until)
        if limit.asked_at and not asked:
            # To forget it: then the fallback counts at once.
            asked = Now(0, 0)
        point = replace(
            point,
            now=_until(limit.amps, limit.until),
            maybe_now=tuple(one for one in (asked, doubt) if one),
            asked_now=None if _is_old(limit, now) else asked,
        )
    return point


def _with_car(
    point: Point,
    session: ChargingSession,
    known: Limits,
    now: datetime,
    *,
    done: bool,
) -> Point:
    """The charging point with what its car needs."""
    if ignores(session, known):
        log.warning("station %s takes more than its limit", session.station_id)
        return Point(point.circuit, point.phases, point.most, listens=False)
    limit = known.get("now")
    agreed = limit.amps if limit and limit.until and limit.until > now else None
    taken = float(max(session.amps)) if session.amps else None
    if taken is None and session.power_w is not None:
        # The most it can be: all of it on one phase.
        taken = float(session.power_w) / VOLTS
    if (
        taken is not None
        and limit
        and limit.answered_at
        and session.measured_at
        and session.measured_at - limit.answered_at <= SETTLED
    ):
        taken = agreed
    charging = agreed is not None and agreed >= LEAST
    turned = [
        at for at in (limit and limit.turned_at, None if charging else session.started_at) if at
    ]
    since = max((now - max(turned)).total_seconds(), 0) if turned else 0
    most = LEAST if done else needs(taken, agreed) if charging and agreed else None
    return replace(point, want=Want(since, charging, most=most))


def _as_planned(point: Point, plan: ChargingPlan) -> Point:
    """The car gets no more than it should now, or comes before the others."""
    if point.want is None:
        return point
    if plan.comes_first:
        return replace(point, want=replace(point.want, priority=1))
    amps = plan.amps
    if amps is None:
        return point
    if amps < LEAST:
        return replace(point, want=None)
    most = amps if point.want.most is None else min(amps, point.want.most)
    return replace(point, want=replace(point.want, most=most))


def needs(taken: float | None, may: int) -> int | None:
    """The most to give a car that takes so much of what it may. None if it could take more."""
    if taken is None or taken >= may - 1:
        return None
    # A little more than it takes, so that it shows when it could take more again.
    return max(LEAST, math.ceil(taken) + 2) if taken < may - 3 else may


def _until(amps: int | None, until: datetime | None) -> Now | None:
    return None if amps is None or until is None else Now(amps, until.timestamp())


def _listens(limit: ChargingLimit, now: datetime) -> bool:
    if limit.refusal and limit.answered_at and now - limit.answered_at < AFTER_REFUSAL:
        return False
    return limit.asked_at is None or not PATIENCE < now - limit.asked_at < ASK_AGAIN
