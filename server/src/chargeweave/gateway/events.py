"""What charging stations report, in the same words for every version of OCPP."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Literal

from chargeweave.gateway.meter import Reading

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

# A car is there.
OCCUPIED: tuple[Status, ...] = (
    "preparing",
    "occupied",
    "charging",
    "suspended_by_car",
    "suspended_by_station",
    "finishing",
)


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


@dataclass(frozen=True)
class SessionReport:
    """News of a charging session. In OCPP 2.0.1 any of them can be the first."""

    transaction_id: str
    at: datetime
    evse: int | None = None
    connector: int | None = None
    # In OCPP 1.6 the server knows every session, because it numbers them.
    may_be_first: bool = True
    # Its place among the session's reports, from OCPP 2.0.1 on.
    sequence: int | None = None
    # The station kept it while it had no connection, so it is about the past.
    offline: bool = False
    # What the car is doing, where the message says so.
    status: Status | None = None
    started: bool = False
    ended: bool = False
    stop_reason: str | None = None
    # The number of the reservation it was started with.
    reservation: int | None = None
    # The card it was started with.
    card_number: str | None = None
    readings: Sequence[Reading] = field(default=())


@dataclass(frozen=True)
class ReservationEnded:
    """The station keeps the charging point no longer. Only OCPP 2.0.1 reports it."""

    number: int


@dataclass(frozen=True)
class FirmwareNews:
    """How far the station is with a new firmware. That it works is only known once it has booted
    with it."""

    status: Literal["downloading", "installing", "failed"]
    # The station's own word for it.
    answer: str
    failure: Literal["download", "install", "signature"] | None = None
    # Which update it is about, from OCPP 2.0.1 on.
    number: int | None = None


@dataclass(frozen=True)
class CanReturn:
    """How much power the car there can give back at most, in watts. From OCPP 2.1 on."""

    evse: int
    watts: Decimal


type Event = (
    Booted
    | StationStatus
    | ConnectorStatus
    | SessionReport
    | ReservationEnded
    | FirmwareNews
    | CanReturn
)


def firmware_news(answer: str, number: int | None = None) -> FirmwareNews | None:
    """The words are the same in every version of OCPP. The newer ones have a few more."""
    match answer:
        case "DownloadScheduled" | "Downloading" | "DownloadPaused" | "Downloaded":
            return FirmwareNews("downloading", answer, None, number)
        case (
            "SignatureVerified"
            | "InstallScheduled"
            | "Installing"
            | "InstallRebooting"
            | "Installed"
        ):
            return FirmwareNews("installing", answer, None, number)
        case "DownloadFailed":
            return FirmwareNews("failed", answer, "download", number)
        case "InvalidSignature":
            return FirmwareNews("failed", answer, "signature", number)
        case "InstallationFailed" | "InstallVerificationFailed":
            return FirmwareNews("failed", answer, "install", number)
        case _:  # nothing is going on
            return None
