"""Gives stations the organisation's cards, so that these can charge without a connection too."""

import asyncio
import logging
from collections.abc import Callable
from itertools import batched

from ocpp.exceptions import OCPPError
from sqlalchemy import select, update
from websockets import ConnectionClosed

from chargeweave.database import Sessions
from chargeweave.gateway.link import Link
from chargeweave.models import Card, Organisation, Station
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

# A change concerns all stations of an organisation. They get it a few at a time.
AT_ONCE = 20
# How many seconds a message waits at most while the gateway is crowded.
LONGEST_WAIT = 60


class CardLists:
    def __init__(self, sessions: Sessions, crowded: Callable[[], bool]) -> None:
        self._sessions = sessions
        self._crowded = crowded
        self._turns = asyncio.Semaphore(AT_ONCE)

    async def bring_up_to_date(self, link: Link) -> None:
        """Sends the cards if the station has older ones. If that fails, the next change or
        connection tries again."""
        async with link.sending_cards, self._turns:
            try:
                while await self._send(link):
                    pass  # They may have changed meanwhile.
            except (OCPPError, TimeoutError, ConnectionClosed) as error:
                log.info("station %s did not take the cards: %r", link.station.id, error)

    async def _give_way(self) -> None:
        """Stations that want to connect go first. With many cards, the lists are most of the
        work."""
        for _ in range(LONGEST_WAIT):
            if not self._crowded():
                return
            await asyncio.sleep(1)

    async def _send(self, link: Link) -> bool:
        """Returns whether there was something to send, and the station took it."""
        station = link.station
        async with self._sessions.begin() as db:
            await enter(db, station.organisation_id)
            found = (
                await db.execute(
                    select(
                        Organisation.cards_version, Station.cards_version, Station.card_list_number
                    )
                    .join(Station, Station.organisation_id == Organisation.id)
                    .where(Station.id == station.id)
                )
            ).one_or_none()
            if found is None:  # The station was deleted, which its next message will show.
                return False
            version, known, number = found
            if version == known:
                return False
            cards = list(
                await db.scalars(
                    select(Card)
                    .where(Card.organisation_id == station.organisation_id)
                    .order_by(Card.id)
                )
            )

        size = await link.prepare_card_list()
        if size is None:
            log.info("station %s keeps no cards", station.id)
            return False
        parts = list(batched(link.listable(cards), size, strict=False)) or [()]
        # Every part needs a higher number than the one before. Saved first, so that no number is
        # used twice when the connection breaks.
        async with self._sessions.begin() as db:
            await enter(db, station.organisation_id)
            await db.execute(
                update(Station)
                .where(Station.id == station.id)
                .values(card_list_number=number + len(parts))
            )
        for index, part in enumerate(parts):
            await self._give_way()
            answer = await link.send_cards(number + index + 1, part, first=index == 0)
            if answer != "Accepted":
                log.info("station %s did not take the cards: %s", station.id, answer)
                return False
        async with self._sessions.begin() as db:
            await enter(db, station.organisation_id)
            await db.execute(
                update(Station).where(Station.id == station.id).values(cards_version=version)
            )
        return True
