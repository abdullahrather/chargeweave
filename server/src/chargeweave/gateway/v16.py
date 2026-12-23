"""OCPP 1.6: what it calls things, turned into the gateway's events."""

from typing import Any

from ocpp.routing import on
from ocpp.v16 import ChargePoint, call_result
from ocpp.v16.enums import Action, DataTransferStatus, RegistrationStatus

from chargeweave.gateway.events import (
    HEARTBEAT_SECONDS,
    Booted,
    ConnectorStatus,
    StationStatus,
    Status,
)
from chargeweave.gateway.link import Link, now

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

    @on(Action.data_transfer)
    def data(self, **_: Any) -> call_result.DataTransfer:
        return call_result.DataTransfer(status=DataTransferStatus.unknown_vendor_id)

    @on(Action.firmware_status_notification)
    def firmware(self, **_: Any) -> call_result.FirmwareStatusNotification:
        return call_result.FirmwareStatusNotification()

    @on(Action.diagnostics_status_notification)
    def diagnostics(self, **_: Any) -> call_result.DiagnosticsStatusNotification:
        return call_result.DiagnosticsStatusNotification()
