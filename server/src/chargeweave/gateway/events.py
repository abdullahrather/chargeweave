"""What charging stations report, in the same words for every version of OCPP."""

from dataclasses import dataclass
from typing import Literal

# How often a station says it is there when it has nothing else to say.
HEARTBEAT_SECONDS = 300

type Status = Literal[
    "available",
    "preparing",
    "occupied",  # OCPP 2.0.1 says only this, whatever the car is doing
    "charging",
    "suspended_by_car",
    "suspended_by_station",
    "finishing",
    "reserved",
    "unavailable",
    "faulted",
]


@dataclass(frozen=True)
class Booted:
    vendor: str
    model: str
    serial_number: str | None
    firmware_version: str | None


@dataclass(frozen=True)
class StationStatus:
    """The station as a whole. Only OCPP 1.6 reports it."""

    status: Status
    error: str | None


@dataclass(frozen=True)
class ConnectorStatus:
    evse: int
    connector: int
    status: Status
    error: str | None = None


type Event = Booted | StationStatus | ConnectorStatus
