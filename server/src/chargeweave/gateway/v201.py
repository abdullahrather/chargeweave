"""OCPP 2.0.1: what it calls things, turned into the gateway's events."""

from typing import Any

from ocpp.routing import on
from ocpp.v201 import ChargePoint, call_result
from ocpp.v201.enums import Action, DataTransferStatusEnumType, RegistrationStatusEnumType

from chargeweave.gateway.events import HEARTBEAT_SECONDS, Booted, ConnectorStatus, Status
from chargeweave.gateway.link import Link, now

STATUSES: dict[str, Status] = {
    "Available": "available",
    "Occupied": "occupied",
    "Reserved": "reserved",
    "Unavailable": "unavailable",
    "Faulted": "faulted",
}


class Link201(Link, ChargePoint):
    @on(Action.boot_notification)
    async def booted(
        self, charging_station: dict[str, Any], **_: Any
    ) -> call_result.BootNotification:
        await self.station.apply(
            Booted(
                vendor=charging_station["vendor_name"],
                model=charging_station["model"],
                serial_number=charging_station.get("serial_number"),
                firmware_version=charging_station.get("firmware_version"),
            )
        )
        return call_result.BootNotification(
            current_time=now(),
            interval=HEARTBEAT_SECONDS,
            status=RegistrationStatusEnumType.accepted,
        )

    @on(Action.heartbeat)
    def heartbeat(self, **_: Any) -> call_result.Heartbeat:
        return call_result.Heartbeat(current_time=now())

    @on(Action.status_notification)
    async def status(
        self, evse_id: int, connector_id: int, connector_status: str, **_: Any
    ) -> call_result.StatusNotification:
        await self.station.apply(ConnectorStatus(evse_id, connector_id, STATUSES[connector_status]))
        return call_result.StatusNotification()

    @on(Action.data_transfer)
    def data(self, **_: Any) -> call_result.DataTransfer:
        return call_result.DataTransfer(status=DataTransferStatusEnumType.unknown_vendor_id)

    @on(Action.firmware_status_notification)
    def firmware(self, **_: Any) -> call_result.FirmwareStatusNotification:
        return call_result.FirmwareStatusNotification()

    @on(Action.log_status_notification)
    def logs(self, **_: Any) -> call_result.LogStatusNotification:
        return call_result.LogStatusNotification()

    @on(Action.security_event_notification)
    def security_event(self, **_: Any) -> call_result.SecurityEventNotification:
        return call_result.SecurityEventNotification()

    @on(Action.notify_event)
    def device_event(self, **_: Any) -> call_result.NotifyEvent:
        return call_result.NotifyEvent()

    @on(Action.notify_report)
    def report(self, **_: Any) -> call_result.NotifyReport:
        return call_result.NotifyReport()
