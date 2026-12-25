"""Asks stations to have cars give something back, and notes what they say. See returning.py."""

import logging

from ocpp.exceptions import OCPPError
from sqlalchemy import func, select, update
from websockets import ConnectionClosed

from chargeweave.database import Sessions
from chargeweave.gateway.link import Link
from chargeweave.models import ChargingSession, ReturnOrder, Station
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)


class ReturnSender:
    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions

    async def send(self, link: Link, *, again: bool) -> bool:
        """Sends the station what it hasn't answered yet, and with `again` all that still counts.
        Returns whether there was anything."""
        sent = False
        async with link.sending_limits:
            if again:
                await self._ask_again(link)
            try:
                while asked := await self._asked(link):
                    sent = True
                    await self._send(link, *asked)
            except (TimeoutError, ConnectionClosed) as error:
                log.info("station %s did not answer to an order: %r", link.station.id, error)
        return sent

    async def _ask_again(self, link: Link) -> None:
        """While it was away it stopped by itself, and may have forgotten it."""
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            await db.execute(
                update(ReturnOrder)
                .where(
                    ReturnOrder.station_id == link.station.id,
                    ReturnOrder.told_at.is_not(None),
                    ReturnOrder.refusal.is_(None),
                    ReturnOrder.amps > 0,
                    ReturnOrder.until > func.now(),
                )
                .values(told_at=None, asked_at=func.now(), before_amps=ReturnOrder.amps)
            )

    async def _asked(self, link: Link) -> tuple[ReturnOrder, ChargingSession] | None:
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            rows = await db.execute(
                select(ReturnOrder, ChargingSession)
                .join(ChargingSession, ChargingSession.id == ReturnOrder.session_id)
                .join(Station, Station.id == ReturnOrder.station_id)
                .where(
                    Station.id == link.station.id,
                    # It may have a newer connection, here or at another gateway.
                    Station.connection_id == link.station.connection_id,
                    ReturnOrder.told_at.is_(None),
                    ReturnOrder.until > func.now(),
                    ChargingSession.ended_at.is_(None),
                    ChargingSession.evse.is_not(None),
                )
                # Less first, because another one may be waiting for that.
                .order_by(ReturnOrder.amps - ReturnOrder.before_amps, ReturnOrder.session_id)
                .limit(1)
            )
            found = rows.one_or_none()
            return found and (found.ReturnOrder, found.ChargingSession)

    async def _send(self, link: Link, order: ReturnOrder, session: ChargingSession) -> None:
        assert session.evse  # noqa: S101  # only those were asked for
        try:
            if order.amps:
                answer = await link.give_back(
                    session.evse, session.transaction_id, order.watts, order.until
                )
                refusal = None if answer == "Accepted" else answer
            else:
                answer = await link.stop_giving(session.evse)
                # It may not have known it any more.
                refusal = None if answer in {"Accepted", "Unknown"} else answer
        except OCPPError as error:
            refusal = error.code
        if refusal:
            log.info("station %s won't have a car give back: %s", link.station.id, refusal)
        # Another car may give more now, or has to instead of this one.
        link.station.power_changed |= bool(refusal) or order.amps < order.before_amps
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            await db.execute(
                update(ReturnOrder)
                .where(
                    ReturnOrder.session_id == order.session_id,
                    # It may have been asked for something else in the meantime.
                    ReturnOrder.asked_at == order.asked_at,
                )
                .values(
                    told_at=func.now(),
                    refusal=refusal,
                    # What it refused changes nothing about what it did before.
                    before_amps=ReturnOrder.before_amps if refusal else 0,
                )
            )
