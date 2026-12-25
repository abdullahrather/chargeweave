"""OCPP 1.6: what it calls things, turned into the gateway's events."""

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from itertools import batched
from typing import Any
from uuid import UUID

from ocpp.routing import on
from ocpp.v16 import ChargePoint, call, call_result
from ocpp.v16.datatypes import (
    AuthorizationData,
    ChargingProfile,
    ChargingSchedule,
    ChargingSchedulePeriod,
    IdTagInfo,
)
from ocpp.v16.enums import (
    Action,
    AuthorizationStatus,
    AvailabilityType,
    ChargingProfileKindType,
    ChargingProfilePurposeType,
    ChargingRateUnitType,
    DataTransferStatus,
    RegistrationStatus,
    ResetType,
    UpdateType,
)

from chargeweave.commands import (
    Command,
    Restart,
    SetAvailability,
    StartCharging,
    Unlock,
    UpdateFirmware,
    card_number,
)
from chargeweave.gateway.events import (
    HEARTBEAT_SECONDS,
    Booted,
    ConnectorStatus,
    SessionReport,
    StationStatus,
    Status,
    firmware_news,
)
from chargeweave.gateway.link import (
    LEVELS,
    SETTINGS_AT_ONCE,
    Link,
    format_time,
    items_at_once,
    limit_id,
    limit_start,
    now,
)
from chargeweave.gateway.meter import Reading, parse_time, readings
from chargeweave.gateway.permission import Permission, judge
from chargeweave.limits import Kind, Limit
from chargeweave.models import Card

STATUSES: dict[str, Status] = {
    "Available": "available",
    "Preparing": "preparing",
    "Charging": "charging",
    "SuspendedEV": "suspended_by_car",
    "SuspendedEVSE": "suspended_by_station",
    "Finishing": "finishing",
    "Reserved": "reserved",
    "Unavailable": "unavailable",
    "Faulted": "faulted",
}


VERDICTS = {
    "accepted": AuthorizationStatus.accepted,
    "blocked": AuthorizationStatus.blocked,
    "expired": AuthorizationStatus.expired,
    "unknown": AuthorizationStatus.invalid,
}


# Whether the station has a list of cards, and uses it when it has no connection.
LIST_SWITCHES = ("LocalAuthListEnabled", "LocalAuthorizeOffline")
LIMIT_UNITS = "ChargingScheduleAllowedChargingRateUnit"


def _info(found: Permission) -> IdTagInfo:
    return IdTagInfo(
        status=VERDICTS[found.verdict],
        expiry_date=format_time(found.expires_at) if found.expires_at else None,
    )


class Link16(Link, ChargePoint):
    @on(Action.boot_notification)
    async def booted(
        self, charge_point_vendor: str, charge_point_model: str, **more: Any
    ) -> call_result.BootNotification:
        await self.station.apply(
            Booted(
                vendor=charge_point_vendor,
                model=charge_point_model,
                serial_number=more.get("charge_point_serial_number"),
                firmware_version=more.get("firmware_version"),
            )
        )
        return call_result.BootNotification(
            current_time=now(), interval=HEARTBEAT_SECONDS, status=RegistrationStatus.accepted
        )

    @on(Action.heartbeat)
    def heartbeat(self, **_: Any) -> call_result.Heartbeat:
        return call_result.Heartbeat(current_time=now())

    @on(Action.status_notification)
    async def status(
        self, connector_id: int, error_code: str, status: str, **_: Any
    ) -> call_result.StatusNotification:
        error = None if error_code == "NoError" else error_code
        # Connector 0 is the station as a whole. 1.6 knows no charging points with several
        # connectors, so each connector is one.
        await self.station.apply(
            StationStatus(STATUSES[status], error)
            if connector_id == 0
            else ConnectorStatus(connector_id, 1, STATUSES[status], error)
        )
        return call_result.StatusNotification()

    @on(Action.authorize)
    async def authorise(self, id_tag: str) -> call_result.Authorize:
        return call_result.Authorize(id_tag_info=await self._verdict(id_tag))

    @on(Action.start_transaction)
    async def start_session(
        self,
        connector_id: int,
        id_tag: str,
        meter_start: int,
        timestamp: str,
        reservation_id: int | None = None,
        **_: Any,
    ) -> call_result.StartTransaction:
        number = await self.station.start_numbered_session(
            connector_id, 1, parse_time(timestamp), meter_start, id_tag, reservation_id
        )
        return call_result.StartTransaction(
            transaction_id=number, id_tag_info=await self._verdict(id_tag)
        )

    async def _verdict(self, id_tag: str) -> IdTagInfo:
        return _info(await self.station.permission(id_tag))

    @on(Action.meter_values)
    async def measured(
        self, meter_value: list[dict[str, Any]], transaction_id: int | None = None, **_: Any
    ) -> call_result.MeterValues:
        if transaction_id is not None:
            read = readings(meter_value)
            await self.station.apply(
                SessionReport(str(transaction_id), read[-1].at, may_be_first=False, readings=read)
            )
        return call_result.MeterValues()

    @on(Action.stop_transaction)
    async def stop_session(
        self,
        transaction_id: int,
        meter_stop: int,
        timestamp: str,
        reason: str = "Local",
        transaction_data: list[dict[str, Any]] | None = None,
        **_: Any,
    ) -> call_result.StopTransaction:
        at = parse_time(timestamp)
        await self.station.apply(
            SessionReport(
                str(transaction_id),
                at,
                may_be_first=False,
                ended=True,
                stop_reason=reason,
                readings=[
                    *readings(transaction_data or []),
                    Reading(at, Decimal(meter_stop), moment="end"),
                ],
            )
        )
        return call_result.StopTransaction()

    @on(Action.data_transfer)
    def data(self, **_: Any) -> call_result.DataTransfer:
        return call_result.DataTransfer(status=DataTransferStatus.unknown_vendor_id)

    @on(Action.firmware_status_notification)
    async def firmware(self, status: str) -> call_result.FirmwareStatusNotification:
        if news := firmware_news(status):
            await self.station.apply(news)
        return call_result.FirmwareStatusNotification()

    @on(Action.diagnostics_status_notification)
    def diagnostics(self, **_: Any) -> call_result.DiagnosticsStatusNotification:
        return call_result.DiagnosticsStatusNotification()

    @on(Action.security_event_notification)
    def security_event(self, **_: Any) -> call_result.SecurityEventNotification:
        return call_result.SecurityEventNotification()

    async def command(self, command_id: UUID, command: Command | UpdateFirmware) -> str:
        match command:
            case StartCharging():
                return await self._ask(
                    call.RemoteStartTransaction(
                        id_tag=card_number(command_id), connector_id=command.evse
                    )
                )
            case Unlock():
                return await self._ask(call.UnlockConnector(connector_id=command.evse))
            case Restart():
                reset = ResetType.hard if command.at_once else ResetType.soft
                return await self._ask(call.Reset(type=reset))
            case SetAvailability():
                on, off = AvailabilityType.operative, AvailabilityType.inoperative
                return await self._ask(
                    call.ChangeAvailability(
                        connector_id=command.evse or 0, type=on if command.available else off
                    )
                )
            case UpdateFirmware():
                # The answer is empty: 1.6 knows no way to refuse.
                await self._request(
                    call.UpdateFirmware(location=command.address, retrieve_date=now())
                )
                return "Accepted"
            case _:
                raise AssertionError(f"stop() stops sessions, not {command_id}")

    async def prepare_card_list(self) -> int | None:
        answer = await self._request(
            call.GetConfiguration(key=[*LIST_SWITCHES, "SendLocalListMaxLength"])
        )
        settings = {entry["key"]: entry.get("value") for entry in answer.configuration_key or []}
        if "LocalAuthListEnabled" not in settings:
            return None
        for name in LIST_SWITCHES:
            if str(settings.get(name)).lower() == "false":
                await self._ask(call.ChangeConfiguration(key=name, value="true"))
        return items_at_once(settings.get("SendLocalListMaxLength"))

    async def read_settings(self, names: Sequence[str]) -> dict[str, str | None]:
        found: dict[str, str | None] = {}
        # A longer name can't be asked for. No station has it.
        for some in batched(
            [name for name in names if len(name) <= 50], SETTINGS_AT_ONCE, strict=False
        ):
            answer = await self._request(call.GetConfiguration(key=list(some)))
            # Upper and lower case don't matter in OCPP, so the station may write it differently.
            said = {
                entry["key"].lower(): entry.get("value") for entry in answer.configuration_key or []
            }
            found |= {name: said[name.lower()] for name in some if name.lower() in said}
        return found

    async def change_setting(self, name: str, value: str) -> str:
        return await self._ask(call.ChangeConfiguration(key=name, value=value))

    def listable(self, cards: Sequence[Card]) -> Sequence[Card]:
        return [card for card in cards if len(card.number) <= 20 and not card.contract_serial]

    async def send_cards(self, number: int, cards: Sequence[Card], *, first: bool) -> str:
        return await self._ask(
            call.SendLocalList(
                list_version=number,
                update_type=UpdateType.full if first else UpdateType.differential,
                local_authorization_list=[
                    AuthorizationData(id_tag=card.number, id_tag_info=_info(judge(card)))
                    for card in cards
                ],
            )
        )

    async def stop(self, transaction_id: str) -> str:
        return await self._ask(call.RemoteStopTransaction(transaction_id=int(transaction_id)))

    async def reserve(self, number: int, evse: int, card: Card, until: datetime) -> str:
        return await self._ask(
            call.ReserveNow(
                connector_id=evse,
                expiry_date=format_time(until),
                id_tag=card.number,
                reservation_id=number,
            )
        )

    async def cancel_reservation(self, number: int) -> str:
        return await self._ask(call.CancelReservation(reservation_id=number))

    async def set_limit(self, limit: Limit, phases: int) -> str:
        in_watts, most = await self._limit(limit.amps, phases)
        return await self._ask(
            call.SetChargingProfile(
                connector_id=limit.evse,
                cs_charging_profiles=ChargingProfile(
                    charging_profile_id=limit_id(limit.evse, limit.kind),
                    stack_level=LEVELS[limit.kind],
                    charging_profile_purpose=ChargingProfilePurposeType.tx_default_profile,
                    charging_profile_kind=ChargingProfileKindType.absolute,
                    valid_to=format_time(limit.until) if limit.until else None,
                    charging_schedule=ChargingSchedule(
                        charging_rate_unit=ChargingRateUnitType.watts
                        if in_watts
                        else ChargingRateUnitType.amps,
                        start_schedule=limit_start(),
                        charging_schedule_period=[ChargingSchedulePeriod(0, most)],
                    ),
                ),
            )
        )

    async def clear_limit(self, evse: int, kind: Kind) -> str:
        return await self._ask(call.ClearChargingProfile(id=limit_id(evse, kind)))

    async def _limit_units(self) -> str | None:
        answer = await self._request(call.GetConfiguration(key=[LIMIT_UNITS]))
        return next((entry.get("value") for entry in answer.configuration_key or []), None)
