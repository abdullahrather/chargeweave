"""OCPP 2.0.1."""

from datetime import UTC, datetime
from typing import Any

from ocpp.routing import on
from ocpp.v201 import ChargePoint, call, call_result
from ocpp.v201.datatypes import (
    ChargingStationType,
    EVSEType,
    IdTokenType,
    MeterValueType,
    SampledValueType,
    TransactionType,
    UnitOfMeasureType,
)
from ocpp.v201.enums import (
    Action,
    BootReasonEnumType,
    ChangeAvailabilityStatusEnumType,
    ChargingStateEnumType,
    ConnectorStatusEnumType,
    IdTokenEnumType,
    MeasurandEnumType,
    ReasonEnumType,
    RequestStartStopStatusEnumType,
    ResetStatusEnumType,
    TransactionEventEnumType,
    TriggerReasonEnumType,
    UnlockStatusEnumType,
)
from websockets.typing import Subprotocol

from chargeweave_simulator.station import Reading, Session, Status, Talk

CHARGING_STATES: dict[Status, ChargingStateEnumType] = {
    "charging": ChargingStateEnumType.charging,
    "suspended_by_car": ChargingStateEnumType.suspended_ev,
    "preparing": ChargingStateEnumType.ev_connected,
    "finishing": ChargingStateEnumType.ev_connected,
}
# Why the message is sent, for the reasons a session ends.
TRIGGERS = {
    "EVDisconnected": TriggerReasonEnumType.ev_communication_lost,
    "Remote": TriggerReasonEnumType.remote_stop,
    "ImmediateReset": TriggerReasonEnumType.reset_command,
    "DeAuthorized": TriggerReasonEnumType.deauthorized,
}


class Talk201(Talk, ChargePoint):
    subprotocol = Subprotocol("ocpp2.0.1")

    async def boot(self) -> tuple[bool, int]:
        answer = await self.ask(
            call.BootNotification(
                charging_station=ChargingStationType(
                    vendor_name=self.station.settings.vendor,
                    model=self.station.settings.model,
                    serial_number=self.station.identity[:25],
                    firmware_version="1.0",
                ),
                reason=BootReasonEnumType.power_up,
            )
        )
        return answer.status == "Accepted", answer.interval

    async def heartbeat(self) -> None:
        await self.ask(call.Heartbeat())

    async def status(self, evse: int, status: Status) -> None:
        known: dict[Status, ConnectorStatusEnumType] = {
            "available": ConnectorStatusEnumType.available,
            "unavailable": ConnectorStatusEnumType.unavailable,
        }
        await self.ask(
            call.StatusNotification(
                timestamp=datetime.now(UTC).isoformat(),
                # What the car is doing is in the session's events.
                connector_status=known.get(status, ConnectorStatusEnumType.occupied),
                evse_id=evse,
                connector_id=1,
            )
        )

    async def authorised(self, card: str) -> bool:
        answer = await self.ask(
            call.Authorize(id_token=IdTokenType(id_token=card, type=IdTokenEnumType.iso14443))
        )
        return bool(answer.id_token_info["status"] == "Accepted")

    async def started(self, session: Session, reading: Reading) -> bool:
        trigger = (
            TriggerReasonEnumType.authorized
            if session.remote_start_id is None
            else TriggerReasonEnumType.remote_start
        )
        answer = await self._event(
            TransactionEventEnumType.started, trigger, session, reading, card=session.card
        )
        # A server that says nothing about the card has nothing against it.
        return bool((answer.id_token_info or {}).get("status", "Accepted") == "Accepted")

    async def measured(self, session: Session, reading: Reading) -> None:
        await self._event(
            TransactionEventEnumType.updated,
            TriggerReasonEnumType.meter_value_periodic,
            session,
            reading,
        )

    async def ended(self, session: Session, reading: Reading, reason: str) -> None:
        await self._event(
            TransactionEventEnumType.ended, TRIGGERS[reason], session, reading, reason=reason
        )

    async def _event(
        self,
        kind: TransactionEventEnumType,
        trigger: TriggerReasonEnumType,
        session: Session,
        reading: Reading,
        *,
        reason: str | None = None,
        card: str | None = None,
    ) -> Any:
        values = [
            _sample(reading.energy_wh, MeasurandEnumType.energy_active_import_register, "Wh"),
            _sample(reading.power_w, MeasurandEnumType.power_active_import, "W"),
        ]
        if reading.soc is not None:
            values.append(_sample(reading.soc, MeasurandEnumType.soc, "Percent"))
        answer = await self.ask(
            call.TransactionEvent(
                event_type=kind,
                timestamp=reading.at.isoformat(),
                trigger_reason=trigger,
                seq_no=session.messages,
                transaction_info=TransactionType(
                    transaction_id=session.id,
                    charging_state=CHARGING_STATES.get(reading.status),
                    stopped_reason=ReasonEnumType(reason) if reason else None,
                    remote_start_id=session.remote_start_id,
                ),
                evse=EVSEType(id=session.point.evse, connector_id=1),
                meter_value=[
                    MeterValueType(timestamp=reading.at.isoformat(), sampled_value=values)
                ],
                id_token=(
                    IdTokenType(id_token=card, type=IdTokenEnumType.iso14443) if card else None
                ),
            )
        )
        session.messages += 1
        return answer

    @on(Action.request_start_transaction)
    def remote_start(
        self,
        id_token: dict[str, Any],
        remote_start_id: int,
        evse_id: int | None = None,
        **_: Any,
    ) -> call_result.RequestStartTransaction:
        return call_result.RequestStartTransaction(
            RequestStartStopStatusEnumType(
                self.station.remote_start(evse_id, id_token["id_token"], remote_start_id)
            )
        )

    @on(Action.request_stop_transaction)
    def remote_stop(self, transaction_id: str) -> call_result.RequestStopTransaction:
        return call_result.RequestStopTransaction(
            RequestStartStopStatusEnumType(self.station.remote_stop(transaction_id))
        )

    @on(Action.unlock_connector)
    def unlock(self, evse_id: int, connector_id: int) -> call_result.UnlockConnector:
        done = connector_id == 1 and self.station.unlock(evse_id)
        return call_result.UnlockConnector(
            UnlockStatusEnumType.unlocked if done else UnlockStatusEnumType.unknown_connector
        )

    @on(Action.reset)
    def reset(self, type: str, **_: Any) -> call_result.Reset:
        return call_result.Reset(
            ResetStatusEnumType(self.station.restart(at_once=type == "Immediate"))
        )

    @on(Action.change_availability)
    def change_availability(
        self, operational_status: str, evse: dict[str, Any] | None = None, **_: Any
    ) -> call_result.ChangeAvailability:
        return call_result.ChangeAvailability(
            ChangeAvailabilityStatusEnumType(
                self.station.set_available(
                    evse["id"] if evse else None, operational_status == "Operative"
                )
            )
        )


def _sample(value: float, measurand: MeasurandEnumType, unit: str) -> SampledValueType:
    return SampledValueType(
        value=value, measurand=measurand, unit_of_measure=UnitOfMeasureType(unit=unit)
    )
