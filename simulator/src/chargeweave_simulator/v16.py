"""OCPP 1.6."""

from datetime import datetime
from typing import Any

from ocpp.routing import on
from ocpp.v16 import ChargePoint, call, call_result
from ocpp.v16.datatypes import KeyValue
from ocpp.v16.enums import (
    Action,
    AvailabilityStatus,
    CancelReservationStatus,
    ChargePointErrorCode,
    ChargePointStatus,
    ChargingProfileStatus,
    ClearChargingProfileStatus,
    ConfigurationStatus,
    FirmwareStatus,
    Reason,
    RemoteStartStopStatus,
    ReservationStatus,
    ResetStatus,
    UnlockStatus,
    UpdateStatus,
)
from websockets.typing import Subprotocol

from chargeweave_simulator.station import Reading, Reservation, Session, Status, Talk

# How long a list of cards may be in one message.
CARDS_AT_ONCE = 10

STATUSES: dict[Status, ChargePointStatus] = {
    "available": ChargePointStatus.available,
    "preparing": ChargePointStatus.preparing,
    "charging": ChargePointStatus.charging,
    "suspended_by_car": ChargePointStatus.suspended_ev,
    "suspended_by_station": ChargePointStatus.suspended_evse,
    "finishing": ChargePointStatus.finishing,
    "reserved": ChargePointStatus.reserved,
    "unavailable": ChargePointStatus.unavailable,
    "faulted": ChargePointStatus.faulted,
}


class Talk16(Talk, ChargePoint):
    subprotocol = Subprotocol("ocpp1.6")

    async def boot(self) -> tuple[bool, int]:
        answer = await self.ask(
            call.BootNotification(
                charge_point_vendor=self.station.settings.vendor,
                charge_point_model=self.station.settings.model,
                charge_point_serial_number=self.station.identity[:25],
                firmware_version=self.station.firmware,
            )
        )
        self.station.clock.set(answer.current_time)
        return answer.status == "Accepted", answer.interval

    async def heartbeat(self) -> None:
        answer = await self.ask(call.Heartbeat())
        self.station.clock.set(answer.current_time)

    async def status(self, evse: int, status: Status) -> None:
        await self.ask(
            call.StatusNotification(
                connector_id=evse,
                error_code=ChargePointErrorCode.ground_failure
                if status == "faulted"
                else ChargePointErrorCode.no_error,
                status=STATUSES[status],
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
                reservation_id=session.reservation,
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
                            *(
                                {
                                    "value": str(amps),
                                    "measurand": "Current.Import",
                                    "unit": "A",
                                    "phase": f"L{phase}",
                                }
                                for phase, amps in enumerate(reading.amps, 1)
                            ),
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

    # The list of cards

    @on(Action.reserve_now)
    def reserve_now(
        self, connector_id: int, expiry_date: str, id_tag: str, reservation_id: int, **_: Any
    ) -> call_result.ReserveNow:
        until = datetime.fromisoformat(expiry_date)
        return call_result.ReserveNow(
            ReservationStatus(
                self.station.reserve(connector_id, Reservation(reservation_id, id_tag, until))
            )
        )

    @on(Action.cancel_reservation)
    def cancel_reservation(self, reservation_id: int) -> call_result.CancelReservation:
        return call_result.CancelReservation(
            CancelReservationStatus(self.station.cancel_reservation(reservation_id))
        )

    async def reservation_expired(self, number: int) -> None:
        """It only shows in the status, that the charging point is free again."""

    @on(Action.get_configuration)
    def get_configuration(self, key: list[str] | None = None) -> call_result.GetConfiguration:
        on = "true" if self.station.card_list_on else "false"
        settings = {
            "LocalAuthListEnabled": (on, False),
            "LocalAuthorizeOffline": (on, False),
            "SendLocalListMaxLength": (str(CARDS_AT_ONCE), True),
        } | {name: (value, False) for name, value in self.station.configuration.items()}
        if self.station.settings.limits_in:
            unit = "Current" if self.station.settings.limits_in == "A" else "Power"
            settings["ChargingScheduleAllowedChargingRateUnit"] = (unit, True)
        asked = key or list(settings)
        return call_result.GetConfiguration(
            configuration_key=[
                KeyValue(key=name, value=settings[name][0], readonly=settings[name][1])  # type: ignore[misc]  # the library says text
                for name in asked
                if name in settings
            ],
            unknown_key=[name for name in asked if name not in settings],
        )

    @on(Action.change_configuration)
    def change_configuration(self, key: str, value: str) -> call_result.ChangeConfiguration:
        if key in self.station.configuration:
            self.station.configuration[key] = value
        elif key in {"LocalAuthListEnabled", "LocalAuthorizeOffline"}:
            self.station.card_list_on = value == "true"
        else:
            return call_result.ChangeConfiguration(ConfigurationStatus.not_supported)
        return call_result.ChangeConfiguration(ConfigurationStatus.accepted)

    @on(Action.send_local_list)
    def send_local_list(
        self,
        list_version: int,
        update_type: str,
        local_authorization_list: list[dict[str, Any]] | None = None,
    ) -> call_result.SendLocalList:
        cards = {}
        for entry in local_authorization_list or []:
            info = entry["id_tag_info"]
            if info["status"] == "Accepted":
                until = info.get("expiry_date")
                cards[entry["id_tag"].upper()] = until and datetime.fromisoformat(until)
        verdict = self.station.take_card_list(list_version, cards, full=update_type == "Full")
        return call_result.SendLocalList(UpdateStatus(verdict))

    # Limits

    @on(Action.set_charging_profile)
    def set_charging_profile(
        self, connector_id: int, cs_charging_profiles: dict[str, Any]
    ) -> call_result.SetChargingProfile:
        profile = cs_charging_profiles
        done = self.take_limit(
            connector_id, profile["charging_profile_id"], profile, profile["charging_schedule"]
        )
        return call_result.SetChargingProfile(
            ChargingProfileStatus.accepted if done else ChargingProfileStatus.rejected
        )

    @on(Action.clear_charging_profile)
    def clear_charging_profile(
        self, id: int | None = None, **_: Any
    ) -> call_result.ClearChargingProfile:
        done = id is not None and self.station.forget_limit(id)
        return call_result.ClearChargingProfile(
            ClearChargingProfileStatus.accepted if done else ClearChargingProfileStatus.unknown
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

    @on(Action.update_firmware)
    def update_firmware(self, location: str, **_: Any) -> call_result.UpdateFirmware:
        self.station.update(location)
        return call_result.UpdateFirmware()

    async def updating(self, status: str, number: int | None) -> None:
        await self.ask(call.FirmwareStatusNotification(status=FirmwareStatus(status)))

    @on(Action.change_availability)
    def change_availability(self, connector_id: int, type: str) -> call_result.ChangeAvailability:
        return call_result.ChangeAvailability(
            AvailabilityStatus(self.station.set_available(connector_id, type == "Operative"))
        )
