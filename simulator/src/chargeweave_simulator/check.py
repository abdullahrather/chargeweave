"""Runs stations that have trouble, and compares what they did with what the server made of it."""

import asyncio
import random
import time
from collections import Counter
from collections.abc import Awaitable, Collection
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from chargeweave_simulator.api import Api
from chargeweave_simulator.bill import Compared, compare_cost
from chargeweave_simulator.grid import Grid, Overload
from chargeweave_simulator.station import Session, Settings, Station, Talk

# Nobody has added this one, so it must not charge.
STRANGER = "SIM-STRANGER"
# How long the last reports may take.
PATIENCE = 180
# Of longer sessions the server shows about this many readings.
MOST_READINGS = 300
# Stripe charges no less, in cents. What costs less is free for guests.
LEAST = 50


@dataclass(frozen=True)
class Result:
    stations: int
    sessions: int
    readings: int
    # What the meters counted, and what the server makes of it.
    energy_wh: int
    known_energy_wh: float
    troubles: Counter[str]
    differences: list[str]
    grid: Grid = field(default_factory=Grid)
    # What the sessions with a price cost by the simulator's own bill, in hundredths by currency.
    owed: Counter[str] = field(default_factory=Counter)
    priced: int = 0
    # Those whose time without charging was not compared.
    held: int = 0
    # What guests have paid.
    paid: Counter[str] = field(default_factory=Counter)
    guests: int = 0

    def __add__(self, other: Result) -> Result:
        return Result(
            self.stations + other.stations,
            self.sessions + other.sessions,
            self.readings + other.readings,
            self.energy_wh + other.energy_wh,
            self.known_energy_wh + other.known_energy_wh,
            self.troubles + other.troubles,
            self.differences + other.differences,
            self.grid + other.grid,
            self.owed + other.owed,
            self.priced + other.priced,
            self.held + other.held,
            self.paid + other.paid,
            self.guests + other.guests,
        )

    @property
    def report(self) -> str:
        lines = [
            f"{self.stations} stations, {self.sessions} sessions, {self.readings} meter readings.",
            f"{self.energy_wh / 1000:,.3f} kWh by the meters, "
            f"{self.known_energy_wh / 1000:,.3f} kWh by the server.",
            *(f"- {name}: {count}" for name, count in sorted(self.troubles.items())),
            "",
            *self._on_the_grid(),
            *self._on_the_bill(),
            f"{len(self.differences)} differences between the stations' records and the server's."
            if self.differences
            else "The server knows every session and every reading as the stations do.",
        ]
        return "\n".join(lines)

    def _on_the_grid(self) -> list[str]:
        if not self.grid.watched:
            return []
        cut_off = [one for one in self.grid.overloads if one.cut_off]
        others = [one for one in self.grid.overloads if not one.cut_off]
        found = (
            f"{len(self.grid.watched)} sites may only take so much from the grid. With everything "
            f"connected, the fullest phase carried {self.grid.fullest:.1%} of its limit"
        )
        found += f", and {_times(others)}." if others else ", and never too much."
        if self.grid.surge:
            found += (
                f" When a building took more, the cars made room within {self.grid.surge} seconds."
            )
        if cut_off:
            most = max(one.amps / one.limit for one in cut_off)
            longest = max(one.seconds for one in cut_off)
            found += (
                " While a station or the building's meter had no connection,"
                f" {_times(cut_off)}: up to {most:.1%}, and for {longest} seconds at most."
            )
        return [found]

    def _on_the_bill(self) -> list[str]:
        if not self.priced:
            return []
        found = (
            f"{self.priced} sessions have a price: {_sums(self.owed)} by the simulator's own bill."
        )
        if self.held:
            found += (
                f" In {self.held} of them load management let the car have nothing for a time, so "
                "what they pay for standing there was not compared and is not in the sum."
            )
        if self.guests:
            found += f" {self.guests} of them were paid by guests: {_sums(self.paid)}."
        return [found]


def _sums(amounts: Counter[str]) -> str:
    return " and ".join(
        f"{amount / 100:,.2f} {currency}" for currency, amount in sorted(amounts.items())
    )


def _times(overloads: list[Overload]) -> str:
    sites = len({one.site for one in overloads})
    return f"it was too much at {sites} sites, {len(overloads)} times"


@dataclass(frozen=True)
class Known:
    """A station as the server knows it, and its last session before the test."""

    id: str
    last_session: str | None = None


async def check(
    address: str,
    api: Api,
    added: list[dict[str, Any]],
    versions: list[type[Talk]],
    *,
    seconds: float,
    seed: int,
) -> Result:
    stations = []
    for number, one in enumerate(added):
        settings = Settings(
            # Every third is a fast charger.
            power_w=150_000 if number % 3 == 2 else 22_000,
            speed=600,
            meter_seconds=0.5,
            cars=True,
            cards=[*api.cards, STRANGER],
            pace=10,
            outages=True,
            lost_answers=0.1,
            wrong_clock=True,
            record=True,
            heartbeat_seconds=5,
        )
        chance = random.Random(f"{seed}-{number}")  # noqa: S311
        stations.append(
            Station(one["identity"], settings, versions[number % len(versions)], chance)
        )
    running = [
        asyncio.create_task(station.run(address, one["password"]))
        for station, one in zip(stations, added, strict=True)
    ]
    try:
        await unless_one_fails(asyncio.sleep(seconds), running)
        async with asyncio.timeout(PATIENCE):
            await unless_one_fails(
                asyncio.gather(*(station.come_to_rest() for station in stations)), running
            )
    finally:
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)
    known = [Known(one["id"]) for one in added]
    return await asyncio.to_thread(compare_all, api, stations, known)


async def unless_one_fails[Result](
    work: Awaitable[Result], running: list[asyncio.Task[None]]
) -> Result:
    waiting = asyncio.ensure_future(work)
    done, _ = await asyncio.wait([waiting, *running], return_when=asyncio.FIRST_COMPLETED)
    for task in done:
        task.result()
    return waiting.result()


def compare_all(api: Api, stations: list[Station], known: list[Known]) -> Result:
    result = Result(0, 0, 0, 0, 0, Counter(), [])
    for station, theirs in zip(stations, known, strict=True):
        # Their IDs grow with time.
        found = [
            (session, api.readings(session["id"]))
            for session in reversed(api.sessions(theirs.id, after=theirs.last_session))
        ]
        bills = _bills(api, station.sessions, [session for session, _ in found])
        payments = {
            session["id"]: payment
            for session, _ in found
            if (payment := _payment_of(api, session["id"]))
        }
        result += Result(
            stations=1,
            sessions=len(station.sessions),
            readings=sum(len(session.readings) for session in station.sessions),
            energy_wh=sum(
                session.readings[-1].energy_wh - session.readings[0].energy_wh
                for session in station.sessions
            ),
            known_energy_wh=sum(session["energy_wh"] or 0 for session, _ in found),
            troubles=station.troubles + Counter({"clock corrections": station.clock.corrections}),
            differences=[
                f"{station.identity}: {difference}"
                for difference in [
                    *compare(station.sessions, found, station.is_16, set(payments)),
                    *(
                        f"session {number}: {difference}"
                        for number, one in bills
                        for difference in one.differences
                    ),
                    *(problem for _, problem in payments.values() if problem),
                ]
            ],
            owed=sum((Counter({one.currency: one.mine}) for _, one in bills), Counter()),
            priced=len(bills),
            held=sum(one.was_held for _, one in bills),
            paid=sum(
                (Counter({one["currency"]: _paid(one)}) for one, _ in payments.values()), Counter()
            ),
            guests=len(payments),
        )
    return result


def _bills(
    api: Api, mine: list[Session], known: list[dict[str, Any]]
) -> list[tuple[int, Compared]]:
    """For each session with a price, and which one it is."""
    if len(mine) != len(known):
        return []
    bills = []
    for number, (session, theirs) in enumerate(zip(mine, known, strict=True), 1):
        if costs := api.costs(theirs["id"]):
            readings = sorted((one.at, one.energy_wh) for one in session.readings)
            booked, was_held = api.booked(theirs["id"]), api.was_held(theirs["id"])
            bills.append((number, compare_cost(readings, costs, booked, was_held)))
    return bills


def _paid(payment: dict[str, Any]) -> int:
    return int(payment["captured"] - payment["refunded"])


def _payment_of(api: Api, session: str) -> tuple[dict[str, Any], str | None] | None:
    """What a guest paid for it, if one did, and what is wrong with that."""
    payment = api.payment(session)
    if payment is None:
        return None
    costs = api.costs(session)
    total = costs["results"][0]["total"] if costs else 0
    for _ in range(30):
        if not (problem := compare_payment(total, payment)):
            return payment, None
        # Something may still be on its way back to the guest.
        time.sleep(1)
        payment = api.payment(session) or payment
    return payment, problem


def compare_payment(total: int, payment: dict[str, Any]) -> str | None:
    owed = min(total, payment["reserved"])
    if owed < LEAST:
        owed = 0
    if _paid(payment) == owed:
        return None
    return f"a guest has paid {_paid(payment)} cents, but the session costs {owed}"


def compare(
    mine: list[Session],
    known: list[tuple[dict[str, Any], list[dict[str, Any]]]],
    is_16: bool,
    paid: Collection[str] = (),
) -> list[str]:
    """Both in the order they began."""
    if len(mine) != len(known):
        return [f"{len(mine)} sessions, but the server knows {len(known)}"]
    differences = []
    for number, (session, (theirs, their_readings)) in enumerate(zip(mine, known, strict=True), 1):
        first, last = session.readings[0], session.readings[-1]
        expected: dict[str, Any] = {
            "evse": session.point.evse,
            # The number that a guest's session has is good only once, so nobody needs to see it.
            "card": None if theirs["id"] in paid else session.card,
            "started_at": first.at,
            "ended_at": last.at,
            "stop_reason": session.stop_reason,
            "energy_wh": last.energy_wh - first.energy_wh,
            "doubt": None,
        }
        found = theirs | {
            name: theirs[name] and datetime.fromisoformat(theirs[name])
            for name in ("started_at", "ended_at")
        }
        differences += [
            f"session {number}: {name} is {value}, but the server says {found[name]}"
            for name, value in expected.items()
            if found[name] != value
        ]
        # OCPP 1.6 tells only the energy at the start and at the end.
        bare = {first.at, last.at} if is_16 else set()
        expected_readings = [
            (
                reading.at,
                reading.energy_wh - first.energy_wh,
                None if reading.at in bare else reading.power_w,
                None if reading.at in bare else reading.soc,
            )
            # By the station's clock, which may have been set back.
            for reading in sorted(session.readings, key=lambda reading: reading.at)
        ]
        found_readings = [
            (datetime.fromisoformat(r["at"]), r["energy_wh"], r["power_w"], r["soc"])
            for r in their_readings
        ]
        expected_readings = _shown(expected_readings)
        if expected_readings != found_readings:
            odd = set(expected_readings) ^ set(found_readings)
            earliest = min(odd, key=lambda reading: reading[0])
            differences.append(f"session {number}: {len(odd)} readings differ, such as {earliest}")
    return differences


def _shown[Reading](readings: list[Reading]) -> list[Reading]:
    """Those that the server picks. If it had lost one, it would pick others."""
    return [
        reading
        for number, reading in enumerate(readings, 1)
        if number == 1
        or number * MOST_READINGS // len(readings) > (number - 1) * MOST_READINGS // len(readings)
    ]
