"""Lets cars wait for cheap electricity, as long as they still get what they need.

When to charge is worked out in optimising.py. Load management takes it as the most that a car
should get now, and still decides itself what the circuits allow. A plan is good for a few minutes
only. When no new one comes, because this process or the prices are gone, cars charge as if there
were none.
"""

import asyncio
import contextlib
import logging
import math
import time
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.balancing import current_plans, running_sessions
from chargeweave.batteries import SILENT, WATTS, batteries_at
from chargeweave.building import PHASES, buildings, own_phases
from chargeweave.changes import POWER, announce, balance_soon
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.models import (
    ChargingPlan,
    ChargingSession,
    Circuit,
    Connector,
    ExchangePrice,
    Site,
    Station,
    Vehicle,
)
from chargeweave.optimising import VOLTS, Battery, Stay, Store, comes_first, optimise
from chargeweave.prices import expected, quarter
from chargeweave.sharing import LEAST, Load, Phase
from chargeweave.sharing import Circuit as Fuse
from chargeweave.solar import left_over
from chargeweave.tenancy import enter
from chargeweave.timetables import LOSSES, Need, need

log = logging.getLogger(__name__)

# Each site is planned this often, in seconds, and when a new quarter of an hour begins.
EVERY = 300
# How often to see whether it is time, in seconds.
LOOK = 15
AT_ONCE = 4
# How long a plan is good: one may be missed.
GOOD_FOR = timedelta(seconds=2 * EVERY + 60)

# A car first charges for so long, to see what it takes.
FIRST = timedelta(minutes=3)
# Cars should have enough some time before their drivers want to leave, and a building is expected
# to take this share of its most later. Both were found with bench/, on weeks for tuning.
RESERVE = timedelta(minutes=45)
BUILDING = 0.5
# Nobody plans further ahead.
MOST_QUARTERS = 2 * 96
# A battery fills up for the hours that cost most, and those come once a day.
BATTERY_QUARTERS = 96
# Prices of so many days are enough to guess those that aren't published yet.
KNOWN = timedelta(days=10)

type Place = tuple[UUID, UUID]


@dataclass(frozen=True)
class Seen:
    """What a car takes, as far as its meter has shown it."""

    amps: int
    phases: tuple[Phase, ...]


@dataclass(frozen=True)
class Going:
    """A car that waits, and its session."""

    session: ChargingSession
    seen: Seen
    stay: Stay
    # What is only usual at the site is a guess, and no reason to come before others.
    sure: bool
    came_first: bool


class Planner:
    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions
        # When each site was planned: in which quarter of an hour, and by the clock of `time`.
        self._planned: dict[Place, tuple[datetime, float]] = {}
        self._asked: set[Place] = set()
        self._news = asyncio.Event()

    def hear(self, names: str) -> None:
        organisation_id, site_id = names.split()
        self._asked.add((UUID(organisation_id), UUID(site_id)))
        self._news.set()

    async def run(self) -> None:
        while True:
            try:
                self._news.clear()
                await self._look()
            except UNREACHABLE as error:
                log.error("nothing was planned, trying again: %r", error)
            except Exception:  # whatever it was, it must go on
                log.exception("nothing was planned, trying again")
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(LOOK):
                    await self._news.wait()

    async def _look(self) -> None:
        now = datetime.now(UTC)
        async with self._sessions.begin() as db:
            rows = await db.execute(
                text("SELECT * FROM sites_to_plan() UNION SELECT * FROM sites_with_batteries()")
            )
            sites: set[Place] = {(row.organisation_id, row.site_id) for row in rows}
            prices = await known_prices(db, now)
        self._planned = {site: at for site, at in self._planned.items() if site in sites}
        asked, self._asked = self._asked, set()
        # Also those where nobody waits any more.
        due = [*asked, *(site for site in sites - asked if self._is_due(site, now))]
        free = asyncio.Semaphore(AT_ONCE)

        async def one(site: Place) -> None:
            async with free:
                self._planned[site] = quarter(now), time.monotonic()
                try:
                    await self.plan(*site, prices)
                except Exception:  # one site must not stop the others
                    log.exception("the cars of site %s were not planned", site[1])

        async with asyncio.TaskGroup() as group:
            for site in due:
                group.create_task(one(site))

    def _is_due(self, site: Place, now: datetime) -> bool:
        if site not in self._planned:
            return True
        planned_in, at = self._planned[site]
        return planned_in != quarter(now) or time.monotonic() - at >= EVERY

    async def plan(
        self, organisation_id: UUID, site_id: UUID, prices: Mapping[datetime, float]
    ) -> None:
        """Works out for the cars of a site when they should charge, and saves it."""
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            found = await _read(db, organisation_id, site_id)
            if found is None:
                return
            now, site, circuits, going, building, others = found
            stays = {id: one.stay for id, one in going.items()}
            hours = max((stay.hours for stay in stays.values()), default=0)
            slots = min(math.ceil(hours * 4) + 1, MOST_QUARTERS)
            batteries = {
                one.circuit_id: Battery(
                    one.circuit_id,
                    one.kw * 1000 / WATTS,
                    one.kwh,
                    float(one.percent) / 100 * one.kwh,
                )
                for one in await batteries_at(db, organisation_id, site_id)
                if one.percent is not None and one.reported_at and now - one.reported_at < SILENT
            }
            if batteries:
                slots = max(slots, BATTERY_QUARTERS)
            nobody = not stays and not batteries
            own = [] if nobody else await left_over(db, circuits, others, now, slots, BUILDING)
        plans: dict[UUID, list[float]] = {}
        if prices and not nobody:
            later = [
                Load(load.circuit, load.phases, round(load.amps * BUILDING))
                for load in _at_most(circuits)
            ]
            loads = [[*building, *others], *[[*later, *others]] * (slots - 1)]
            fuses: dict[Hashable, Fuse] = {c.id: Fuse(c.amps, c.parent_id) for c in circuits}
            costs = [price + float(site.on_top) / 100 for price in expected(prices, now, slots)]
            # Seconds, at worst, in which this process should still hear the others.
            plans = await asyncio.to_thread(
                optimise,
                fuses,
                loads,
                stays,
                costs,
                own=own,
                sold=float(site.fed_in) / 100,
                batteries=batteries,
            )
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            cars = {id: plan for id, plan in plans.items() if id in going}
            await _save(db, organisation_id, site_id, now, going, cars)
            for one in await batteries_at(db, organisation_id, site_id, lock=True):
                if one.circuit_id in plans:
                    one.planned_watts = round(plans[one.circuit_id][0] * WATTS)
                    one.planned_until = now + GOOD_FOR
                    await balance_soon(db, organisation_id, site_id)


async def known_prices(db: AsyncSession, now: datetime) -> dict[datetime, float]:
    """In euros for a kWh."""
    rows = await db.execute(
        select(ExchangePrice.starts_at, ExchangePrice.euros_per_mwh).where(
            ExchangePrice.starts_at > now - KNOWN
        )
    )
    return {at.astimezone(UTC): float(euros) / 1000 for at, euros in rows}


async def _read(
    db: AsyncSession, organisation_id: UUID, site_id: UUID
) -> tuple[datetime, Site, Sequence[Circuit], dict[UUID, Going], list[Load], list[Load]] | None:
    now = (await db.execute(select(func.now()))).scalar_one()
    site = await db.scalar(
        select(Site).where(Site.organisation_id == organisation_id, Site.id == site_id)
    )
    if site is None:
        return None
    circuits = (
        await db.scalars(
            select(Circuit).where(
                Circuit.organisation_id == organisation_id, Circuit.site_id == site_id
            )
        )
    ).all()
    stations = {
        station.id: station
        for station in await db.scalars(
            select(Station).where(
                Station.organisation_id == organisation_id,
                Station.site_id == site_id,
                Station.circuit_id.is_not(None),
            )
        )
    }
    sessions = await running_sessions(db, stations)
    ids = [session.id for session in sessions.values()]
    before = {
        plan.session_id: plan
        for plan in await db.scalars(select(ChargingPlan).where(ChargingPlan.session_id.in_(ids)))
    }
    vehicles = {
        vehicle.id: vehicle
        for vehicle in await db.scalars(
            select(Vehicle).where(Vehicle.id.in_({one.vehicle_id for one in sessions.values()}))
        )
    }
    # These have stopped by themselves. Nobody knows when they want more.
    full = {
        (connector.station_id, connector.evse)
        for connector in await db.scalars(
            select(Connector).where(
                Connector.station_id.in_(stations), Connector.status == "suspended_by_car"
            )
        )
    }
    going, others = {}, []
    for place, session in sessions.items():
        station = stations[place[0]]
        seen = _seen(station, session, before.get(session.id))
        stay = None
        if seen:
            vehicle = vehicles.get(session.vehicle_id) if session.vehicle_id else None
            stay = _stay(site, station, session, vehicle, seen, now, full=place in full)
        if seen and stay:
            plan = before.get(session.id)
            going[session.id] = Going(session, seen, *stay, plan is not None and plan.comes_first)
        else:
            others += _taken(station, session)
    return now, site, circuits, going, (await buildings(db, circuits)).now, others


def _amps(station: Station, session: ChargingSession) -> dict[Phase, float]:
    """What the car takes from each phase of the circuit, by the last reading."""
    phases = own_phases(station)
    if session.amps:
        return {
            phase: float(amps) for phase, amps in zip(phases, session.amps, strict=False) if amps
        }
    if session.power_w:
        return dict.fromkeys(phases, float(session.power_w) / VOLTS / len(phases))
    return {}


def _taken(station: Station, session: ChargingSession) -> list[Load]:
    assert station.circuit_id  # noqa: S101  # only those were asked for
    return [
        Load(station.circuit_id, frozenset({phase}), math.ceil(amps))
        for phase, amps in _amps(station, session).items()
    ]


def _seen(station: Station, session: ChargingSession, plan: ChargingPlan | None) -> Seen | None:
    """What the car takes at most, once that has shown."""
    before = None
    if plan:
        before = Seen(plan.car_amps, tuple(p for p in PHASES if p in plan.car_phases))
    if not session.measured_at or session.measured_at - session.started_at < FIRST:
        return before
    # What is left flows for lamps and heating, not into the battery.
    taken = {phase: amps for phase, amps in _amps(station, session).items() if amps > 1}
    amps = math.ceil(max(taken.values(), default=0))
    if amps < LEAST or (before and amps <= before.amps):
        return before
    return Seen(min(amps, cast(int, station.amps)), tuple(taken))


def _stay(
    site: Site,
    station: Station,
    session: ChargingSession,
    vehicle: Vehicle | None,
    seen: Seen,
    now: datetime,
    *,
    full: bool,
) -> tuple[Stay, bool] | None:
    """What the car needs and whether that is sure, or none if it doesn't have to wait."""
    if session.kept_wh is None:
        return None
    got = float(session.kept_wh) / 1000
    wanted = need(
        session,
        got,
        now,
        timetable=vehicle.timetable if vehicle else None,
        battery_kwh=vehicle.battery_kwh if vehicle else None,
        stay_hours=site.stay_hours,
        stay_kwh=site.stay_kwh,
    )
    if wanted is None:
        return None
    store = _store(session, vehicle, seen, wanted, wanted.kwh - got, full=full)
    kwh = 0 if full else max(wanted.kwh - got, 0)
    if not kwh and store is None:
        return None
    # When it is time to leave, it takes all it can get.
    hours = max((wanted.leaves_at - RESERVE - now) / timedelta(hours=1), 0.25)
    charging = any(amps >= LEAST for amps in _amps(station, session).values())
    stay = Stay(station.circuit_id, frozenset(seen.phases), seen.amps, kwh, hours, charging, store)
    return stay, wanted.source != "site"


def _store(
    session: ChargingSession,
    vehicle: Vehicle | None,
    seen: Seen,
    wanted: Need,
    missing_kwh: float,
    *,
    full: bool,
) -> Store | None:
    """The battery of the car, if it may and can give something back."""
    if vehicle is None or vehicle.keeps_percent is None or vehicle.battery_kwh is None:
        return None
    # What is only usual at the site doesn't say that this car can do without.
    if session.soc is None or not session.can_return_w or wanted.source == "site":
        return None
    amps = int(session.can_return_w / (VOLTS * len(seen.phases)))
    if amps < LEAST:
        return None
    size = vehicle.battery_kwh
    inside = float(session.soc) / 100 * size
    if wanted.percent:
        leaves_with = wanted.percent / 100 * size
    else:
        leaves_with = min(max(inside + missing_kwh / LOSSES, 0), size)
    if full:  # by its own account
        leaves_with = min(leaves_with, inside)
    return Store(amps, inside, vehicle.keeps_percent / 100 * size, leaves_with)


def _at_most(circuits: Iterable[Circuit]) -> list[Load]:
    return [Load(c.id, frozenset(PHASES), c.building_amps) for c in circuits if c.building_amps]


async def _save(
    db: AsyncSession,
    organisation_id: UUID,
    site_id: UUID,
    now: datetime,
    going: Mapping[UUID, Going],
    plans: Mapping[UUID, Sequence[float]],
) -> None:
    station_of = {
        row.id: row.station_id
        for row in await db.execute(
            select(ChargingSession.id, ChargingSession.station_id)
            .join(Station, Station.id == ChargingSession.station_id)
            .where(Station.organisation_id == organisation_id, Station.site_id == site_id)
            .where(ChargingSession.ended_at.is_(None))
        )
    }
    before = {
        plan.session_id: (plan.amps, plan.comes_first, plan.returns)
        for plan in (await current_plans(db, station_of, now)).values()
    }
    # Who has enough by now, or can't be planned any more, doesn't wait.
    over = before.keys() - plans.keys()
    await db.execute(
        update(ChargingPlan).where(ChargingPlan.session_id.in_(over)).values(until=now)
    )
    rows = []
    after: dict[UUID, tuple[int | None, bool, int]] = {}
    for id, amps in plans.items():
        if id not in station_of:  # it ended meanwhile
            continue
        most = going[id].seen.amps
        car = going[id]
        # Of a car that stays longer than anybody plans, nobody knows yet.
        near = car.stay.hours * 4 <= MOST_QUARTERS
        first = car.sure and near and comes_first(car.stay, amps, before=car.came_first)
        # The plan leaves the others what they take now. One that comes first gets some of that.
        returns = 0 if first else _to_return(amps[0])
        after[id] = None if first else _to_give(amps[0], most), first, returns
        rows.append(
            {
                "session_id": id,
                "organisation_id": organisation_id,
                "planned_at": now,
                "until": now + GOOD_FOR,
                "amps": after[id][0],
                "comes_first": first,
                "returns": returns,
                "car_amps": most,
                "car_phases": "".join(sorted(going[id].seen.phases)),
                "starts_at": quarter(now),
                "quarters": [round(one) for one in amps],
            }
        )
    if rows:
        new = insert(ChargingPlan).values(rows)
        columns = {name: new.excluded[name] for name in rows[0] if name != "session_id"}
        await db.execute(new.on_conflict_do_update(index_elements=["session_id"], set_=columns))
    # No plan and one that changes nothing are the same for load management.
    nothing = None, False, 0
    changed = {
        (organisation_id, station_of[id])
        for id in before.keys() | after.keys()
        if before.get(id, nothing) != after.get(id, nothing)
    }
    await announce(db, changed, POWER)
    await announce(db, changed)


def _to_return(amps: float) -> int:
    """What it should give back, which the plan has below zero."""
    whole = math.floor(-amps + 1e-6)
    return whole if whole >= LEAST else 0


def _to_give(amps: float, most: int) -> int | None:
    """The most that load management should give. None for all it can: maybe the car takes more
    than it has shown."""
    whole = round(amps)
    if whole >= most:
        return None
    return whole if whole >= LEAST else 0
