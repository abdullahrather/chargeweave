"""What charging points may take from the grid, and asking stations to keep to it.

A station keeps two limits for each charging point. The one for now runs out by itself. When the
station hears nothing any more, the fallback counts, which has no end.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.models import ChargingLimit

# Says which station has to be asked for something.
CHANNEL = "charging_limits"

# More than any charging point takes, for when there is no limit.
UNLIMITED = 1000

type Kind = Literal["now", "fallback"]


@dataclass(frozen=True)
class Limit:
    evse: int
    kind: Kind
    # The most it may take from each phase.
    amps: int
    until: datetime | None = None


async def ask(
    db: AsyncSession, organisation_id: UUID, station_id: UUID, limit: Limit, *, forget: bool = False
) -> None:
    """Has the station's gateway send the limit, once the transaction is through.

    The station may have heard what it was asked for before, even if it hasn't answered.
    """
    new = insert(ChargingLimit).values(
        organisation_id=organisation_id,
        station_id=station_id,
        evse=limit.evse,
        kind=limit.kind,
        asked_at=func.clock_timestamp(),
        asked_amps=None if forget else limit.amps,
        asked_until=None if forget else limit.until,
    )
    old = ChargingLimit
    unanswered = old.asked_at.is_not(None)
    await db.execute(
        new.on_conflict_do_update(
            index_elements=[old.station_id, old.evse, old.kind],
            set_={
                "doubt_amps": case(
                    (
                        unanswered,
                        func.greatest(old.doubt_amps, func.coalesce(old.asked_amps, UNLIMITED)),
                    ),
                    else_=old.doubt_amps,
                ),
                "doubt_until": case(
                    (
                        unanswered,
                        func.greatest(old.doubt_until, func.coalesce(old.asked_until, old.until)),
                    ),
                    else_=old.doubt_until,
                ),
                "asked_at": new.excluded.asked_at,
                "asked_amps": new.excluded.asked_amps,
                "asked_until": new.excluded.asked_until,
            },
        )
    )
    await db.execute(select(func.pg_notify(CHANNEL, str(station_id))))
