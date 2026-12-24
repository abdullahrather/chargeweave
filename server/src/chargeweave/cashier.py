"""Has everything done that belongs to a payment: at Stripe, and at the charging station.

It asks again until Stripe has answered, and books what happened in the same database transaction
that says it is done. Each order happens once at Stripe, see stripe.py.

When a guest has paid, it has the station start. While the car charges, it watches that the cost
stays within what is reserved, and has the station stop in time. If the guest wants, it tells their
phone what becomes of the car, see push.py.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.charging import GOES_ON
from chargeweave.commands import StartCharging, StopCharging, send, status_of
from chargeweave.costs import has_stopped, work_out
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.inventory import is_online
from chargeweave.invoices import keep_invoices
from chargeweave.ledger import book_payment
from chargeweave.models import (
    ChargingSession,
    Connector,
    Payment,
    PaymentOrder,
    PriceListVersion,
    Station,
    StationCommand,
)
from chargeweave.payments import order, order_of, settle
from chargeweave.pricing import Prices
from chargeweave.push import LAST, News, Phones, words
from chargeweave.stripe import Known, NotNow, Refused, Stripe
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

EVERY = 1.0
AT_ONCE = 10
# Longer than anything with Stripe takes. After that another server may try.
LEASE = timedelta(minutes=2)
# How often it looks whether a guest has paid, if Stripe doesn't tell.
LOOK_EVERY = timedelta(minutes=1)
LONGEST_WAIT = 600

# How often it looks at a car that should begin, and at one that charges.
SOON = timedelta(seconds=2)
FOLLOW_EVERY = timedelta(seconds=10)
# How long a guest who has paid has to plug in.
PLUG_IN = timedelta(minutes=10)
# How long before the money is used up the station is told to stop: some take a while, and what
# they say of the car may be a minute old.
AHEAD = timedelta(minutes=2)
STOP_AGAIN = timedelta(seconds=30)
# How long before that ends the guest's phone is told to hurry.
REMIND = timedelta(minutes=3)

# With these a car is there or may come.
READY = ("available", "preparing", "occupied", "finishing")


class Cashier:
    def __init__(self, sessions: Sessions, stripe: Stripe, phones: Phones | None = None) -> None:
        self._sessions = sessions
        self._stripe = stripe
        self._phones = phones

    async def run(self) -> None:
        while True:
            try:
                more = await self.look()
            except UNREACHABLE as error:
                log.error("payments were not looked at, trying again: %r", error)
                more = False
            except Exception:  # whatever it was, the next ones must go on
                log.exception("payments were not looked at, trying again")
                more = False
            if not more:
                await asyncio.sleep(EVERY)

    async def look(self) -> bool:
        """Returns whether there may be more to do right now."""
        async with self._sessions() as db:
            query = select("*").select_from(func.payments_due(AT_ONCE))
            due = (await db.execute(query)).all()
        await asyncio.gather(*(self._work_on(*one) for one in due))
        return len(due) == AT_ONCE

    async def _work_on(self, organisation_id: UUID, payment_id: UUID) -> None:
        try:
            await self._do(organisation_id, payment_id)
        except UNREACHABLE as error:
            log.error("payment %s has to wait: %r", payment_id, error)
        except Exception:  # one payment must not stop the others
            log.exception("payment %s has to wait", payment_id)
        if self._phones:
            try:
                await self._tell(self._phones, organisation_id, payment_id)
            except Exception:  # the money doesn't wait for a phone
                log.exception("the phone of payment %s was not told", payment_id)

    async def _tell(self, phones: Phones, organisation_id: UUID, payment_id: UUID) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            payment = await db.scalar(
                select(Payment)
                .where(Payment.id == payment_id, Payment.phone.is_not(None))
                .with_for_update(skip_locked=True)
            )
            if payment is None or payment.phone is None:
                return
            session = await find_session(db, payment)
            news = await _news(db, payment, session)
            if news is None or news in payment.phone_told:
                return
            # Written down first, so that nobody is told twice.
            payment.phone_told = [*payment.phone_told, news]
            phone = payment.phone
            if news in LAST:
                payment.phone = None
            wh = (session.meter_wh or 0) - (session.meter_start_wh or 0) if session else 0
            title, text = words(payment, news, float(max(wh, 0)) / 1000)
        if not await phones.tell(phone, title, text):
            async with self._sessions.begin() as db:
                await enter(db, organisation_id)
                gone = update(Payment).where(Payment.id == payment_id, Payment.phone == phone)
                await db.execute(gone.values(phone=None))

    async def _do(self, organisation_id: UUID, payment_id: UUID) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            now = await _now(db)
            payment = await db.scalar(
                select(Payment)
                .where(Payment.id == payment_id, Payment.look_at <= now)
                .with_for_update(skip_locked=True)
            )
            if payment is None:
                return  # another server is at it
            ordered = await order_of(db, payment)
            if payment.state == "reserved" and not ordered and not payment.told:
                await follow(db, payment)
                return
            payment.look_at = until = now + LEASE
            payment.tries += 1
        known: Known | None = None
        problem = refused = None
        try:
            known = await self._ask(payment, ordered)
        except NotNow as error:
            problem = str(error)
            log.warning("payment %s: %s", payment_id, problem)
        except Refused as error:
            problem = refused = str(error)
            log.error("payment %s was refused: %s", payment_id, problem)

        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            now = await _now(db)
            payment = await db.get_one(Payment, payment_id, with_for_update=True)
            if ordered:
                ordered = await db.get_one(PaymentOrder, ordered.id)
                if ordered.done_at:
                    return  # it took so long that another server has done it
            elif payment.look_at != until:
                return  # something was ordered or told in the meantime
            payment.problem = problem
            if problem and not refused:
                payment.look_at = now + timedelta(seconds=min(2**payment.tries, LONGEST_WAIT))
                return
            payment.look_at = None
            payment.tries = 0
            payment.told = False
            if ordered:
                ordered.done_at = now
                ordered.refused = refused
            if refused:
                if ordered is None or ordered.kind != "refund":
                    payment.state = "failed"
                else:
                    await keep_invoices(db, payment)
            elif ordered:
                await self._finish(db, payment, ordered, known)
            elif known:
                payment.state = known.state if known.state != "captured" else "reserved"
                if known.state == "open":
                    payment.look_at = now + LOOK_EVERY
                elif payment.state == "reserved":
                    payment.reserved_at = payment.reserved_at or now
                    payment.look_at = now

    async def _ask(self, payment: Payment, ordered: PaymentOrder | None) -> Known | None:
        """Without an order, it finds out how things are."""
        if payment.reference is None:
            # The server stopped before it knew the page, so no guest has seen it either.
            return Known("expired")
        if ordered is None:
            return await self._stripe.look(payment.reference)
        if ordered.kind == "capture":
            return await self._stripe.capture(payment.reference, ordered.amount, ordered.id)
        if ordered.kind == "release":
            await self._stripe.release(payment.reference, ordered.id)
        else:
            await self._stripe.refund(payment.reference, ordered.amount, ordered.id, payment.id)
        return None

    async def _finish(
        self, db: AsyncSession, payment: Payment, ordered: PaymentOrder, known: Known | None
    ) -> None:
        if ordered.kind == "release":
            payment.state = "released"
            return
        fee = 0
        if known:
            # What Stripe says counts, also if someone took another amount on its website.
            ordered.amount = payment.captured = known.captured
            payment.fee = fee = known.fee or 0
            payment.state = "captured"
        else:
            payment.refunded += ordered.amount
        await db.flush()
        await book_payment(db, payment, ordered, fee)
        if payment.session_id:
            await settle(db, payment.session_id)
        # If something is to be given back right away, it waits for that.
        if not await order_of(db, payment):
            await keep_invoices(db, payment)


async def _now(db: AsyncSession) -> datetime:
    """By the database's clock, which decides what is due."""
    return (await db.execute(select(func.now()))).scalar_one()


async def follow(db: AsyncSession, payment: Payment) -> None:
    """Has a car start that is paid for, and stop in time. Call it with the payment locked."""
    now = await _now(db)
    payment.look_at = now + SOON
    station = await db.get(Station, payment.station_id)
    if station is None:
        await _give_up(db, payment)
        return
    session = await find_session(db, payment)
    if session is None:
        await _wait_for_car(db, payment, station, now)
    elif session.ended_at or session.abandoned:
        if not session.cost_due:
            payment.look_at = None
            await settle(db, session.id)
    else:
        payment.look_at = now + FOLLOW_EVERY
        payment.stop_wanted = payment.stop_wanted or await _is_used_up(db, payment, session)
        last = payment.stop_sent_at
        if payment.stop_wanted and is_online(station) and (not last or last + STOP_AGAIN <= now):
            await send(db, station, StopCharging(kind="stop", session_id=session.id))
            payment.stop_sent_at = now


async def _wait_for_car(
    db: AsyncSession, payment: Payment, station: Station, now: datetime
) -> None:
    if payment.command_id is None:
        # Two guests may have paid at the same moment. Only one of them gets the point.
        await db.refresh(station, with_for_update={"key_share": True})
        if payment.stop_wanted or not await is_free(db, station, payment.evse, but=payment.id):
            await _give_up(db, payment)
            return
        start = StartCharging(kind="start", evse=payment.evse)
        payment.command_id = (await send(db, station, start)).id
        return
    command = await db.get_one(StationCommand, payment.command_id)
    too_late = payment.reserved_at is None or payment.reserved_at + PLUG_IN <= now
    # One that has no answer may still have been heard.
    if payment.stop_wanted or too_late or status_of(command) in ("rejected", "not_supported"):
        await _give_up(db, payment)


async def _give_up(db: AsyncSession, payment: Payment) -> None:
    # So that no car begins any more, see gateway/permission.py.
    payment.stop_wanted = True
    await order(db, payment, "release", payment.reserved)


async def find_session(db: AsyncSession, payment: Payment) -> ChargingSession | None:
    """The one that was paid for. It says so with the number that the start command had."""
    if payment.session_id:
        return await db.get(ChargingSession, payment.session_id)
    session: ChargingSession | None = await db.scalar(
        select(ChargingSession)
        .join(
            StationCommand,
            (StationCommand.station_id == ChargingSession.station_id)
            & (StationCommand.card_number == ChargingSession.card_number),
        )
        .where(
            ChargingSession.organisation_id == payment.organisation_id,
            StationCommand.id == payment.command_id,
        )
        .order_by(ChargingSession.id)
        .limit(1)
    )
    if session:
        payment.session_id = session.id
        await db.flush()
    return session


async def _news(db: AsyncSession, payment: Payment, session: ChargingSession | None) -> News | None:
    """What the guest would want to know now."""
    if payment.state in ("captured", "released", "expired", "failed"):
        return "over" if session else "not_begun"
    if payment.state != "reserved" or payment.stop_wanted:
        return None
    if session is None:
        late = payment.reserved_at and payment.reserved_at + PLUG_IN - REMIND <= await _now(db)
        return "plug_in" if late else None
    if session.ended_at or session.abandoned:
        return None
    return "full" if await has_stopped(db, session) else None


async def _is_used_up(db: AsyncSession, payment: Payment, session: ChargingSession) -> bool:
    if session.price_version_id is None:
        return False
    version = await db.get_one(PriceListVersion, session.price_version_id)
    soon = await work_out(db, session, Prices.model_validate(version.prices), ahead=AHEAD)
    return soon.total > payment.reserved


async def is_free(
    db: AsyncSession, station: Station, evse: int, *, but: UUID | None = None
) -> bool:
    """Whether a car could begin to charge there now. `but` is the payment that asks."""
    if not is_online(station):
        return False
    here = (ChargingSession.station_id == station.id) & (ChargingSession.evse == evse)
    if await db.scalar(select(ChargingSession.id).where(here, GOES_ON).limit(1)):
        return False
    # Another guest may have paid and is about to plug in.
    if await db.scalar(
        select(Payment.id)
        .where(
            Payment.organisation_id == station.organisation_id,
            Payment.station_id == station.id,
            Payment.evse == evse,
            Payment.state == "reserved",
            Payment.session_id.is_(None),
            Payment.command_id.is_not(None),
            ~Payment.stop_wanted,
            Payment.id.is_distinct_from(but),
        )
        .limit(1)
    ):
        return False
    ready = select(Connector.station_id).where(
        Connector.station_id == station.id, Connector.evse == evse, Connector.status.in_(READY)
    )
    return await db.scalar(ready.limit(1)) is not None
