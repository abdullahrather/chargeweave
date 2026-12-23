"""Sends stations the limits they are asked to keep, and notes what they say."""

import logging
from typing import Any, cast

from ocpp.exceptions import OCPPError
from sqlalchemy import case, delete, func, select, update
from websockets import ConnectionClosed

from chargeweave.database import Sessions
from chargeweave.gateway.link import Link
from chargeweave.limits import Kind, Limit
from chargeweave.models import ChargingLimit, Station
from chargeweave.sharing import LEAST
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)


class LimitSender:
    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions

    async def send(self, link: Link, *, again: bool) -> bool:
        """Sends what the station is asked for until it has answered everything. With `again` also
        what it agreed to before. Returns whether there was anything.

        What it doesn't answer is sent again with the next request or connection.
        """
        sent = False
        async with link.sending_limits:
            if again:
                await self._ask_again(link)
            try:
                # One at a time: while the station answers, the next one may have changed.
                while asked := await self._asked(link):
                    sent = True
                    await self._send(link, *asked)
            except (TimeoutError, ConnectionClosed) as error:
                log.info("station %s did not answer to a limit: %r", link.station.id, error)
        return sent

    async def _ask_again(self, link: Link) -> None:
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            await db.execute(
                update(ChargingLimit)
                .where(
                    ChargingLimit.station_id == link.station.id,
                    ChargingLimit.asked_at.is_(None),
                    ChargingLimit.amps.is_not(None),
                )
                .values(
                    asked_at=func.now(),
                    asked_amps=ChargingLimit.amps,
                    asked_until=ChargingLimit.until,
                )
            )

    async def _asked(self, link: Link) -> tuple[ChargingLimit, int] | None:
        """What to send next, with the number of phases the station is on."""
        less = ChargingLimit.asked_amps < ChargingLimit.amps
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            rows = await db.execute(
                select(ChargingLimit, Station.phases)
                .join(Station, Station.id == ChargingLimit.station_id)
                .where(
                    Station.id == link.station.id,
                    # It may have a newer connection, here or at another gateway.
                    Station.connection_id == link.station.connection_id,
                    ChargingLimit.asked_at.is_not(None),
                    # It isn't asked for what has run out already.
                    ChargingLimit.asked_until.is_(None) | (ChargingLimit.asked_until > func.now()),
                )
                # Less comes first, because a circuit may carry too much, and before that less right
                # now. Then what it may take in the worst case, before what it may take now.
                .order_by(
                    (less & (ChargingLimit.kind == "now")).is_not(True),
                    less.is_not(True),
                    ChargingLimit.evse,
                    ChargingLimit.kind,
                )
                .limit(1)
            )
            found = rows.one_or_none()
            return found and (found.ChargingLimit, len(found.phases or "L1L2L3") // 2)

    async def _send(self, link: Link, asked: ChargingLimit, phases: int) -> None:
        kind = cast(Kind, asked.kind)
        refusal = None
        try:
            if asked.asked_amps is None:
                answer = await link.clear_limit(asked.evse, kind)
                # It may not have known it any more.
                refusal = None if answer in {"Accepted", "Unknown"} else answer
            else:
                limit = Limit(asked.evse, kind, asked.asked_amps, asked.asked_until)
                answer = await link.set_limit(limit, phases)
                refusal = None if answer == "Accepted" else answer
        except OCPPError as error:
            refusal = error.code
        if refusal:
            log.info("station %s refused a limit: %s", link.station.id, refusal)
        link.station.power_changed |= refusal != asked.refusal or _makes_room(asked)

        this = (
            (ChargingLimit.station_id == asked.station_id)
            & (ChargingLimit.evse == asked.evse)
            & (ChargingLimit.kind == asked.kind)
        )
        # It may have been asked for something else in the meantime.
        still_asked = ChargingLimit.asked_at == asked.asked_at
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            if refusal is None and asked.asked_amps is None:
                gone = await db.scalar(
                    delete(ChargingLimit).where(this, still_asked).returning(ChargingLimit.evse)
                )
                if gone is not None:
                    return
            values: dict[str, Any] = {"refusal": refusal, "answered_at": func.now()}
            if refusal is None:
                # It hears the messages in order, so it is certain now what it goes by.
                values |= {
                    "amps": asked.asked_amps,
                    "until": asked.asked_until,
                    "doubt_amps": None,
                    "doubt_until": None,
                    "turned_at": case(
                        (
                            (func.coalesce(ChargingLimit.amps, 0) >= LEAST)
                            == ((asked.asked_amps or 0) >= LEAST),
                            func.coalesce(ChargingLimit.turned_at, func.now()),
                        ),
                        else_=func.now(),
                    ),
                }
            await db.execute(update(ChargingLimit).where(this).values(**values))
            await db.execute(
                update(ChargingLimit)
                .where(this, still_asked)
                .values(asked_at=None, asked_amps=None, asked_until=None)
            )


def _makes_room(asked: ChargingLimit) -> bool:
    """Whether others may get more once this is agreed to. Most limits are only renewed."""
    return (
        asked.kind == "fallback"
        or asked.amps is None
        or asked.asked_amps is None
        or asked.asked_amps < asked.amps
    )
