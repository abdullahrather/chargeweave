"""Writes down charging sessions from what the stations report.

Reports come late, twice, or in the wrong order when a station was offline or an answer got lost.
So nothing here depends on the order in which one session's reports arrive, or on how often.
"""

import logging
from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import exists, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from chargeweave.gateway.events import OCCUPIED, SessionReport
from chargeweave.gateway.meter import Reading
from chargeweave.models import ChargingSession, Connector, MeterReading, Reservation, Station

log = logging.getLogger(__name__)

# Nearly all reports are the next reading of a session that goes on. Doing everything for them in
# one statement lets a gateway take several times as many. It only takes reports that are newer than
# all before them, so that the result is the same as in Recorder._record.
_NEXT_READING = text("""
    WITH session AS (
        UPDATE charging_sessions SET
            received = received + CASE WHEN CAST(:sequence AS integer) IS NULL THEN '{}'
                ELSE int4multirange(int4range(:sequence, :sequence + 1)) END,
            meter_wh = coalesce(CAST(:energy_wh AS numeric), meter_wh),
            power_w = coalesce(CAST(:power_w AS numeric), power_w),
            returned_w = coalesce(CAST(:returned_w AS numeric), returned_w),
            soc = coalesce(CAST(:soc AS numeric), soc),
            amps = coalesce(CAST(:amps AS numeric[]), amps),
            measured_at = :read_at
        WHERE station_id = :station AND transaction_id = :transaction
            AND start_reported AND ended_at IS NULL AND NOT abandoned
            AND meter_start_wh IS NOT NULL AND end_wh IS NULL
            AND measured_at < :read_at AND evse IS NOT NULL
            -- Few cars give anything back, and then this isn't enough.
            AND (CAST(:returned_wh AS numeric) IS NULL OR returned_meter_wh = :returned_wh)
            AND evse = coalesce(CAST(:evse AS integer), evse)
            AND coalesce(connector, 0) = coalesce(CAST(:connector AS integer), connector, 0)
            AND (CAST(:sequence AS integer) IS NULL OR coalesce(upper(received), 0) <= :sequence)
        RETURNING id, organisation_id, evse, connector
    ), reading AS (
        INSERT INTO meter_readings (
            organisation_id, session_id, at, energy_wh, power_w, returned_wh, returned_w, soc
        )
        SELECT organisation_id, id, :read_at, :energy_wh, :power_w, :returned_wh, :returned_w, :soc
        FROM session
    ), connector AS (
        UPDATE connectors SET status = :status, updated_at = now() FROM session
        WHERE connectors.station_id = :station AND connectors.evse = session.evse
            AND connectors.connector = coalesce(session.connector, connectors.connector)
            AND connectors.status = ANY(:changeable) AND connectors.status <> :status
    )
    SELECT id FROM session
""")


class Recorder:
    """Records the sessions of one station, in the caller's transaction."""

    def __init__(self, db: AsyncSession, organisation_id: UUID, station_id: UUID) -> None:
        self._db = db
        self._organisation_id = organisation_id
        self._station_id = station_id

    async def start_numbered(
        self,
        evse: int,
        connector: int,
        at: datetime,
        meter_wh: Decimal,
        card_number: str,
        number: int | None = None,
        reservation: int | None = None,
    ) -> int:
        """A session in OCPP 1.6, where the server gives it a number.

        A station that got no answer reports the start again, and gets the same number.
        """
        # One at a time per station, so that no number is given out twice.
        await self._db.execute(
            select(Station.id).where(Station.id == self._station_id).with_for_update()
        )
        known = await self._db.scalar(
            select(ChargingSession.number).where(
                ChargingSession.station_id == self._station_id,
                ChargingSession.number.is_not(None),
                ChargingSession.evse == evse,
                ChargingSession.connector == connector,
                ChargingSession.started_at == at,
            )
        )
        if known is not None:
            return known
        if number is None:
            last = await self._db.scalar(
                select(func.max(ChargingSession.number)).where(
                    ChargingSession.station_id == self._station_id
                )
            )
            number = (last or 0) + 1
        await self._record(
            SessionReport(
                str(number),
                at,
                evse=evse,
                connector=connector,
                started=True,
                card_number=card_number,
                reservation=reservation,
                readings=[Reading(at, meter_wh, moment="begin")],
            ),
            number,
        )
        return number

    async def report(self, report: SessionReport) -> None:
        if not await self._is_next_reading(report):
            await self._record(report, None)

    async def _is_next_reading(self, report: SessionReport) -> bool:
        """Records the report if it is nothing but the next reading. Returns whether it was."""
        if report.started or report.ended or report.card_number or len(report.readings) != 1:
            return False
        [reading] = report.readings
        if reading.moment:
            return False
        # A report from the past says nothing about the connector now.
        status = None if report.offline else report.status
        found = await self._db.scalar(
            _NEXT_READING,
            {
                "station": self._station_id,
                "transaction": report.transaction_id,
                "sequence": report.sequence,
                "evse": report.evse,
                "connector": report.connector,
                "read_at": reading.at,
                "energy_wh": reading.energy_wh,
                "power_w": reading.power_w,
                "returned_wh": reading.returned_wh,
                "returned_w": reading.returned_w,
                "soc": reading.soc,
                "amps": reading.amps and list(reading.amps),
                "status": status,
                "changeable": list(CHANGEABLE),
            },
        )
        return found is not None

    async def _record(self, report: SessionReport, number: int | None) -> None:
        session = await self._db.scalar(
            select(ChargingSession)
            .where(
                ChargingSession.station_id == self._station_id,
                ChargingSession.transaction_id == report.transaction_id,
            )
            .with_for_update()
        )
        if session is None:
            if not report.may_be_first and number is None:
                log.warning("station %s reports on a session nobody knows", self._station_id)
                return
            session = ChargingSession(
                organisation_id=self._organisation_id,
                station_id=self._station_id,
                transaction_id=report.transaction_id,
                number=number,
                started_at=report.at,
                start_reported=False,
                received=[],
                returned_wh=Decimal(0),
                abandoned=False,
            )
            self._db.add(session)

        newest = not session.received or (report.sequence or 0) >= max(
            part.upper or 0 for part in session.received
        )
        newly_ended = report.ended and session.ended_at is None
        ongoing = not session.abandoned
        placed = session.evse is None and report.evse is not None
        _merge(session, report)
        await self._db.flush()
        if report.sequence is not None:
            await self._mark_received(session, report.sequence)
        if placed:
            await self._abandon_earlier(session)
        if report.reservation is not None:
            await self.end_reservation(report.reservation)
        if report.readings or report.ended:
            await self._measure(session, report.readings)
        ongoing = ongoing and not session.abandoned
        if session.ended_at is not None:
            session.abandoned = False
        if session.ended_at is not None or session.abandoned:
            session.cost_due = True
        # A session from the past says nothing about the connector now.
        if not ongoing or report.offline:
            return
        if newly_ended:
            # The car may have left already.
            await self._set_connector(session, "finishing", OCCUPIED)
        elif report.status and newest and session.ended_at is None:
            await self._set_connector(session, report.status, CHANGEABLE)

    async def end_reservation(self, number: int) -> None:
        await self._db.execute(
            update(Reservation)
            .where(
                Reservation.station_id == self._station_id,
                Reservation.number == number,
                Reservation.ended_at.is_(None),
            )
            .values(ended_at=func.now())
        )

    async def _mark_received(self, session: ChargingSession, sequence: int) -> None:
        one = func.int4multirange(func.int4range(sequence, sequence + 1))
        await self._db.execute(
            update(ChargingSession)
            .where(ChargingSession.id == session.id)
            .values(received=ChargingSession.received.op("+")(one))
        )

    async def _abandon_earlier(self, session: ChargingSession) -> None:
        """A charging point serves one car at a time: an earlier session must be over.

        Stations report the starts in order. Their clocks are less reliable.
        """
        same_place = (ChargingSession.station_id == self._station_id) & (
            ChargingSession.evse == session.evse
        )
        await self._db.execute(
            update(ChargingSession)
            .where(same_place, ChargingSession.id < session.id)
            .where(ChargingSession.ended_at.is_(None))
            .values(abandoned=True, cost_due=True)
        )
        session.abandoned = bool(
            await self._db.scalar(
                select(exists().where(same_place, ChargingSession.id > session.id))
            )
        )

    async def _measure(self, session: ChargingSession, readings: Iterable[Reading]) -> None:
        readings = list(readings)
        merged: dict[datetime, dict[str, Decimal | None]] = {}
        for reading in readings:
            known = merged.setdefault(reading.at, dict.fromkeys(VALUES))
            for name in VALUES:
                known[name] = _larger(known[name], getattr(reading, name))
        if merged:
            new = insert(MeterReading).values(
                [
                    {
                        "organisation_id": self._organisation_id,
                        "session_id": session.id,
                        "at": at,
                        **values,
                    }
                    for at, values in merged.items()
                ]
            )
            await self._db.execute(
                new.on_conflict_do_update(
                    index_elements=[MeterReading.session_id, MeterReading.at],
                    # The larger one, so that the order doesn't matter here either.
                    set_={
                        name: func.greatest(getattr(MeterReading, name), new.excluded[name])
                        for name in VALUES
                    },
                )
            )

        def nearest(column: InstrumentedAttribute[Any], *, first: bool = False) -> Any:
            order = MeterReading.at.asc() if first else MeterReading.at.desc()
            return (
                select(column)
                .where(MeterReading.session_id == session.id, column.is_not(None))
                .order_by(order)
                .limit(1)
                .scalar_subquery()
            )

        row = (
            await self._db.execute(
                select(
                    nearest(MeterReading.energy_wh, first=True).label("first_wh"),
                    nearest(MeterReading.energy_wh).label("last_wh"),
                    nearest(MeterReading.power_w).label("power_w"),
                    nearest(MeterReading.returned_w).label("returned_w"),
                    nearest(MeterReading.soc).label("soc"),
                    nearest(MeterReading.at).label("at"),
                )
            )
        ).one()
        # This one only counts up. So the smallest and the largest will do, also when the station's
        # clock was wrong.
        least, most = (
            await self._db.execute(
                select(
                    func.min(MeterReading.returned_wh), func.max(MeterReading.returned_wh)
                ).where(MeterReading.session_id == session.id)
            )
        ).one()
        session.returned_meter_wh = most
        if most is not None and least is not None:
            session.returned_wh = most - least
        # The registers at the start and the end count whatever the station's clock said.
        session.meter_start_wh = row.first_wh if session.begin_wh is None else session.begin_wh
        session.meter_wh = row.last_wh if session.end_wh is None else session.end_wh
        session.power_w = None if session.ended_at else row.power_w
        session.returned_w = None if session.ended_at else row.returned_w
        session.soc, session.measured_at = row.soc, row.at
        for reading in readings:
            if reading.amps and reading.at == row.at:
                session.amps = list(reading.amps)
        if session.ended_at:
            session.amps = None

    async def _set_connector(
        self, session: ChargingSession, status: str, changeable: tuple[str, ...]
    ) -> None:
        if session.evse is None:
            return
        connector = update(Connector).where(
            Connector.station_id == self._station_id,
            Connector.evse == session.evse,
            Connector.status.in_(changeable),
            Connector.status != status,
        )
        if session.connector is not None:
            connector = connector.where(Connector.connector == session.connector)
        await self._db.execute(connector.values(status=status, updated_at=func.now()))


# The states of a connector that a session knows better than the connector itself.
CHANGEABLE = (*OCCUPIED, "available", "reserved")
VALUES = ("energy_wh", "power_w", "returned_wh", "returned_w", "soc")


def _merge(session: ChargingSession, report: SessionReport) -> None:
    if report.started:
        known = session.started_at if session.start_reported else report.at
        session.started_at, session.start_reported = min(known, report.at), True
    elif not session.start_reported:
        session.started_at = min(session.started_at, report.at)
    # The card that stops a session may be another one of the same driver.
    if report.card_number is not None and not report.ended:
        session.card_number = report.card_number.upper()
    if report.evse is not None:
        session.evse = report.evse
    if report.connector is not None:
        session.connector = report.connector
    if report.ended and (session.ended_at is None or report.at > session.ended_at):
        session.ended_at, session.stop_reason = report.at, report.stop_reason
    for reading in report.readings:
        if reading.moment == "begin" and session.begin_wh is None:
            session.begin_wh = reading.energy_wh
        elif reading.moment == "end":
            session.end_wh = _larger(session.end_wh, reading.energy_wh)


def _larger(one: Decimal | None, other: Decimal | None) -> Decimal | None:
    if one is None or other is None:
        return other if one is None else one
    return max(one, other)
