"""Gives stations the organisation's cards, so that these can charge without a connection too."""

import asyncio
import logging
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


class CardLists:
    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions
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

    async def _send(self, link: Link) -> bool:
        """Returns whether there was something to send, and the station took it."""
        station = link.station
        async with self._sessions.begin() as db:
            await enter(db, station.organisation_id)
            version, known, number = (
                await db.execute(
                    select(
                        Organisation.cards_version, Station.cards_version, Station.card_list_number
                    )
                    .join(Station, Station.organisation_id == Organisation.id)
                    .where(Station.id == station.id)
                )
            ).one()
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
