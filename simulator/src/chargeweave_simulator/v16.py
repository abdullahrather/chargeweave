"""OCPP 1.6."""

from typing import Any

from ocpp.routing import on
from ocpp.v16 import ChargePoint, call, call_result
from ocpp.v16.enums import (
    Action,
    AvailabilityStatus,
    ChargePointErrorCode,
    ChargePointStatus,
    Reason,
    RemoteStartStopStatus,
    ResetStatus,
    UnlockStatus,
)
from websockets.typing import Subprotocol

from chargeweave_simulator.station import Reading, Session, Status, Talk

STATUSES: dict[Status, ChargePointStatus] = {
    "available": ChargePointStatus.available,
    "preparing": ChargePointStatus.preparing,
    "charging": ChargePointStatus.charging,
    "suspended_by_car": ChargePointStatus.suspended_ev,
    "finishing": ChargePointStatus.finishing,
    "unavailable": ChargePointStatus.unavailable,
}


class Talk16(Talk, ChargePoint):
    subprotocol = Subprotocol("ocpp1.6")

    async def boot(self) -> tuple[bool, int]:
        answer = await self.ask(
            call.BootNotification(
                charge_point_vendor=self.station.settings.vendor,
                charge_point_model=self.station.settings.model,
                charge_point_serial_number=self.station.identity[:25],
                firmware_version="1.0",
            )
        )
        return answer.status == "Accepted", answer.interval

    async def heartbeat(self) -> None:
        await self.ask(call.Heartbeat())

    async def status(self, evse: int, status: Status) -> None:
        await self.ask(
            call.StatusNotification(
                connector_id=evse, error_code=ChargePointErrorCode.no_error, status=STATUSES[status]
            )
        )

    async def authorised(self, card: str) -> bool:
        answer = await self.ask(call.Authorize(id_tag=card[:20]))
        return bool(answer.id_tag_info["status"] == "Accepted")

    async def started(self, session: Session, reading: Reading) -> bool:
        answer = await self.ask(
            call.StartTransaction(
                connector_id=session.point.evse,
                id_tag=session.card[:20],
                meter_start=reading.energy_wh,
                timestamp=reading.at.isoformat(),
            )
        )
        session.id = str(answer.transaction_id)
        return bool(answer.id_tag_info["status"] == "Accepted")

    async def measured(self, session: Session, reading: Reading) -> None:
        await self.ask(
            call.MeterValues(
                connector_id=session.point.evse,
                transaction_id=int(session.id),
                meter_value=[
                    {
                        "timestamp": reading.at.isoformat(),
                        "sampled_value": [
                            {
                                "value": str(reading.energy_wh),
                                "measurand": "Energy.Active.Import.Register",
                                "unit": "Wh",
                            },
                            {
                                "value": str(reading.power_w),
                                "measurand": "Power.Active.Import",
                                "unit": "W",
                            },
                            {"value": str(reading.soc), "measurand": "SoC", "unit": "Percent"},
                        ],
                    }
                ],
            )
        )

    async def ended(self, session: Session, reading: Reading, reason: str) -> None:
        await self.ask(
            call.StopTransaction(
                transaction_id=int(session.id),
                meter_stop=reading.energy_wh,
                timestamp=reading.at.isoformat(),
                reason=Reason(reason),
            )
        )

    @on(Action.remote_start_transaction)
    def remote_start(
        self, id_tag: str, connector_id: int | None = None, **_: Any
    ) -> call_result.RemoteStartTransaction:
        return call_result.RemoteStartTransaction(
            RemoteStartStopStatus(self.station.remote_start(connector_id, id_tag))
        )

    @on(Action.remote_stop_transaction)
    def remote_stop(self, transaction_id: int) -> call_result.RemoteStopTransaction:
        return call_result.RemoteStopTransaction(
            RemoteStartStopStatus(self.station.remote_stop(str(transaction_id)))
        )

    @on(Action.unlock_connector)
    def unlock(self, connector_id: int) -> call_result.UnlockConnector:
        done = self.station.unlock(connector_id)
        return call_result.UnlockConnector(
            UnlockStatus.unlocked if done else UnlockStatus.not_supported
        )

    @on(Action.reset)
    def reset(self, type: str) -> call_result.Reset:
        return call_result.Reset(ResetStatus(self.station.restart(at_once=type == "Hard")))

    @on(Action.change_availability)
    def change_availability(self, connector_id: int, type: str) -> call_result.ChangeAvailability:
        return call_result.ChangeAvailability(
            AvailabilityStatus(self.station.set_available(connector_id, type == "Operative"))
        )
