"""Cars that give something back: how much each may give now, and asking their stations for it.

When it is worth it is worked out in waiting.py. What a car gives only ever covers what the site
takes anyway. Nothing goes to the grid, and nobody counts on it: load management keeps enough room
for the moment it stops.
"""

from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.limits import CHANNEL
from chargeweave.models import ChargingSession, ReturnOrder
from chargeweave.optimising import VOLTS
from chargeweave.sharing import LEAST, Circuit, Load, Phase, carried

# So much less than the site takes, in watts, because that changes from second to second.
KEPT = 500
# A car isn't asked for more unless it is at least this many amps.
WORTH_IT = 2
# Without a new order it stops after this time, and by itself much sooner when the station is
# offline.
GOOD_FOR = timedelta(minutes=10)
RENEW = GOOD_FOR / 2
# How wrong a station's clock may be.
MARGIN = timedelta(minutes=2)
# One that doesn't answer is asked again after a while.
ASK_AGAIN = timedelta(minutes=2)
# A car that couldn't may be able to later.
AFTER_REFUSAL = timedelta(minutes=10)


@dataclass(frozen=True)
class Giver:
    """A car that could give something back."""

    circuit: Hashable
    phases: frozenset[Phase]
    # What it should give on each phase, and what it may be giving already.
    wanted: int
    now: int = 0

    @property
    def watts(self) -> int:
        """For each amp."""
        return VOLTS * len(self.phases)


def share_returns[Id: Hashable](
    circuits: Mapping[Hashable, Circuit], givers: Mapping[Id, Giver], watts: float
) -> dict[Id, int]:
    """The amps that each gives on its phases, together no more than `watts`.

    Every circuit could carry them all, as if nobody took anything there.
    """
    # Those that give already go on, so that they don't take turns.
    order = sorted(givers, key=lambda id: not givers[id].now)
    share: dict[Id, int] = {}
    for id in order:
        share[id] = _fits(circuits, givers, share, id, watts)
    # Whoever is to give less has to do so first, before another one gives more.
    there = {id: giver.now for id, giver in givers.items()}
    for id in order:
        if share[id] > givers[id].now:
            others = {other: amps for other, amps in there.items() if other != id}
            most = min(share[id], _fits(circuits, givers, others, id, watts))
            share[id] = there[id] = max(most, givers[id].now)
    return share


def _fits[Id: Hashable](
    circuits: Mapping[Hashable, Circuit],
    givers: Mapping[Id, Giver],
    others: Mapping[Id, int],
    id: Id,
    watts: float,
) -> int:
    giver = givers[id]
    left = watts - sum(amps * givers[other].watts for other, amps in others.items())
    on = carried(
        circuits, [Load(givers[o].circuit, givers[o].phases, amps) for o, amps in others.items()]
    )
    places = carried(circuits, [Load(giver.circuit, giver.phases, 1)])
    room = min(circuits[place[0]].amps - on.get(place, 0) for place in places)
    amps = min(giver.wanted, room, int(left // giver.watts))
    return amps if amps >= LEAST else 0


def gives(order: ReturnOrder | None, now: datetime) -> int:
    """The most amps that it may be giving on each phase."""
    if order is None or now >= order.until + MARGIN:
        return 0
    if order.told_at is None:
        return max(order.amps, order.before_amps)
    return order.before_amps if order.refusal else order.amps


def may_ask(order: ReturnOrder | None, now: datetime) -> bool:
    """Unless it has refused just now."""
    if order is None or order.refusal is None or order.told_at is None:
        return True
    return now - order.told_at >= AFTER_REFUSAL


def is_news(order: ReturnOrder | None, amps: int, now: datetime) -> bool:
    """Whether the station has to be asked for this."""
    if order is None or now >= order.until:
        return amps > 0
    if order.told_at is None and now - order.asked_at >= ASK_AGAIN:
        return True
    before = order.before_amps if order.refusal else order.amps
    if amps < before or (amps and not before):
        return True
    if amps >= before + WORTH_IT:
        return True
    return bool(before) and order.until - now < RENEW


async def orders_at(db: AsyncSession, sessions: Iterable[UUID]) -> dict[UUID, ReturnOrder]:
    query = select(ReturnOrder).where(ReturnOrder.session_id.in_(list(sessions)))
    return {order.session_id: order for order in await db.scalars(query)}


async def ask_back(
    db: AsyncSession, session: ChargingSession, amps: int, watts: int, now: datetime
) -> None:
    """Has the station's gateway ask for it, once the transaction is through."""
    new = insert(ReturnOrder).values(
        session_id=session.id,
        organisation_id=session.organisation_id,
        station_id=session.station_id,
        amps=amps,
        watts=watts,
        until=now + GOOD_FOR,
        asked_at=func.clock_timestamp(),
    )
    old = ReturnOrder
    await db.execute(
        new.on_conflict_do_update(
            index_elements=[old.session_id],
            set_={
                "before_amps": case(
                    (old.told_at.is_(None), func.greatest(old.before_amps, old.amps)),
                    (old.refusal.is_not(None), old.before_amps),
                    else_=old.amps,
                ),
                "amps": new.excluded.amps,
                "watts": new.excluded.watts,
                # One that doesn't hear that it has to stop does so when the last order runs out.
                "until": new.excluded.until if amps else old.until,
                "asked_at": new.excluded.asked_at,
                "told_at": None,
                "refusal": None,
            },
        )
    )
    await db.execute(select(func.pg_notify(CHANNEL, str(session.station_id))))
