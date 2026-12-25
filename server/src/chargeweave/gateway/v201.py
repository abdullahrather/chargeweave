"""OCPP 2.0.1: what it calls things, turned into the gateway's events."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from itertools import batched
from typing import Any
from uuid import UUID

from ocpp.routing import after, on
from ocpp.v201 import ChargePoint, call, call_result
from ocpp.v201.datatypes import (
    AuthorizationData,
    ChargingProfileType,
    ChargingSchedulePeriodType,
    ChargingScheduleType,
    ComponentType,
    EVSEType,
    FirmwareType,
    GetVariableDataType,
    IdTokenInfoType,
    IdTokenType,
    SetVariableDataType,
    VariableType,
)
from ocpp.v201.enums import (
    Action,
    AuthorizationStatusEnumType,
    AuthorizeCertificateStatusEnumType,
    CertificateSigningUseEnumType,
    ChargingProfileKindEnumType,
    ChargingProfilePurposeEnumType,
    ChargingRateUnitEnumType,
    DataTransferStatusEnumType,
    GenericStatusEnumType,
    GetCertificateIdUseEnumType,
    GetVariableStatusEnumType,
    IdTokenEnumType,
    InstallCertificateUseEnumType,
    MessageTriggerEnumType,
    OperationalStatusEnumType,
    RegistrationStatusEnumType,
    ResetEnumType,
    UpdateEnumType,
)

from chargeweave.certificates import Hashes, plain_emaid
from chargeweave.commands import (
    Command,
    Restart,
    SetAvailability,
    StartCharging,
    Unlock,
    UpdateFirmware,
    card_number,
    firmware_number,
)
from chargeweave.gateway.contracts import CertificateState, Proof
from chargeweave.gateway.events import (
    HEARTBEAT_SECONDS,
    Booted,
    ConnectorStatus,
    ReservationEnded,
    SessionReport,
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
from chargeweave.gateway.meter import parse_time, readings
from chargeweave.gateway.permission import Permission, judge
from chargeweave.limits import Kind, Limit
from chargeweave.models import Card

STATUSES: dict[str, Status] = {
    "Available": "available",
    "Occupied": "occupied",
    "Reserved": "reserved",
    "Unavailable": "unavailable",
    "Faulted": "faulted",
}


CHARGING_STATES: dict[str, Status] = {
    "EVConnected": "preparing",
    "Charging": "charging",
    "SuspendedEV": "suspended_by_car",
    "SuspendedEVSE": "suspended_by_station",
}

VERDICTS = {
    "accepted": AuthorizationStatusEnumType.accepted,
    "blocked": AuthorizationStatusEnumType.blocked,
    "expired": AuthorizationStatusEnumType.expired,
    "unknown": AuthorizationStatusEnumType.unknown,
}


# Whether the station has a list of cards, and uses it when it has no connection.
LIST_SWITCHES = (("LocalAuthListCtrlr", "Enabled"), ("AuthCtrlr", "LocalAuthorizeOffline"))
LIST_ITEMS = ("LocalAuthListCtrlr", "ItemsPerMessage")
LIMIT_UNITS = ("SmartChargingCtrlr", "RateUnit")


def _component_and_variable(name: str) -> tuple[str, str] | None:
    """The two parts of a setting's name; None if no station can have it."""
    component, _, variable = name.partition(".")
    return (component, variable) if 0 < len(component) <= 50 and 0 < len(variable) <= 50 else None


def number_of(id_token: dict[str, Any]) -> str:
    text: str = id_token["id_token"]
    return plain_emaid(text) if id_token["type"] == IdTokenEnumType.e_maid else text


def _token(card: Card) -> IdTokenType:
    kinds = IdTokenEnumType
    return IdTokenType(card.number, kinds.e_maid if card.contract_serial else kinds.iso14443)


def _info(found: Permission) -> IdTokenInfoType:
    return IdTokenInfoType(
        status=VERDICTS[found.verdict],
        cache_expiry_date_time=format_time(found.expires_at) if found.expires_at else None,
    )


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

    @on(Action.authorize)
    async def authorise(
        self,
        id_token: dict[str, Any],
        certificate: str | None = None,
        iso15118_certificate_hash_data: list[dict[str, Any]] | None = None,
        **_: Any,
    ) -> call_result.Authorize:
        verdict, state = await self._verdict_on_car(
            id_token, certificate, iso15118_certificate_hash_data
        )
        return call_result.Authorize(
            id_token_info=verdict,
            certificate_status=state and AuthorizeCertificateStatusEnumType(state),
        )

    async def _verdict_on_car(
        self,
        id_token: dict[str, Any],
        certificate: str | None,
        hashes: list[dict[str, Any]] | None,
    ) -> tuple[IdTokenInfoType, CertificateState | None]:
        """Also what is to be said about the car's certificate, if it is about one."""
        state = None
        if id_token["type"] == IdTokenEnumType.e_maid:
            called = [
                Hashes(
                    one["hash_algorithm"],
                    one["issuer_name_hash"],
                    one["issuer_key_hash"],
                    one["serial_number"],
                )
                for one in hashes or []
            ]
            state = await self.station.contract_state(
                number_of(id_token), Proof(certificate, called)
            )
        if state in {None, "Accepted", "ContractCancelled"}:
            verdict = await self._verdict(id_token)
            # A cancelled contract doesn't charge, not even where everybody may.
            if state != "ContractCancelled" or verdict.status != VERDICTS["accepted"]:
                return verdict, state
        return IdTokenInfoType(status=AuthorizationStatusEnumType.invalid), state

    @on(Action.transaction_event)
    async def session_event(
        self,
        event_type: str,
        timestamp: str,
        seq_no: int,
        transaction_info: dict[str, Any],
        evse: dict[str, Any] | None = None,
        meter_value: list[dict[str, Any]] | None = None,
        id_token: dict[str, Any] | None = None,
        offline: bool = False,
        reservation_id: int | None = None,
        **_: Any,
    ) -> call_result.TransactionEvent:
        started, ended = event_type == "Started", event_type == "Ended"
        read = readings(meter_value or [])
        # Saying which reading is the first or the last is optional.
        if started and read and not any(reading.moment == "begin" for reading in read):
            read[0] = replace(read[0], moment="begin")
        if ended and read and not any(reading.moment == "end" for reading in read):
            read[-1] = replace(read[-1], moment="end")
        # Before the end is written down: the card is still that of a session which goes on.
        stopped = await self._verdict(id_token) if id_token and ended else None
        await self.station.apply(
            SessionReport(
                transaction_info["transaction_id"],
                parse_time(timestamp),
                evse=evse["id"] if evse else None,
                connector=evse.get("connector_id") if evse else None,
                sequence=seq_no,
                offline=offline,
                status=CHARGING_STATES.get(transaction_info.get("charging_state", "")),
                started=started,
                ended=ended,
                # OCPP leaves the reason out when the driver stopped it at the station.
                stop_reason=transaction_info.get("stopped_reason", "Local") if ended else None,
                reservation=reservation_id,
                card_number=(id_token and number_of(id_token)) or None,
                readings=read,
            )
        )
        return call_result.TransactionEvent(
            id_token_info=await self._verdict(id_token) if id_token and not ended else stopped
        )

    async def _verdict(self, id_token: dict[str, Any]) -> IdTokenInfoType:
        # The station is set to let everyone charge.
        if id_token["type"] == IdTokenEnumType.no_authorization:
            return IdTokenInfoType(status=AuthorizationStatusEnumType.accepted)
        is_contract = id_token["type"] == IdTokenEnumType.e_maid
        return _info(await self.station.permission(number_of(id_token), is_contract=is_contract))

    @on(Action.meter_values)
    def measured(self, **_: Any) -> call_result.MeterValues:
        """Values outside a session. Those of a session come with its events."""
        return call_result.MeterValues()

    @on(Action.reservation_status_update)
    async def reservation_ended(
        self, reservation_id: int, **_: Any
    ) -> call_result.ReservationStatusUpdate:
        await self.station.apply(ReservationEnded(reservation_id))
        return call_result.ReservationStatusUpdate()

    @on(Action.data_transfer)
    def data(self, **_: Any) -> call_result.DataTransfer:
        return call_result.DataTransfer(status=DataTransferStatusEnumType.unknown_vendor_id)

    @on(Action.firmware_status_notification)
    async def firmware(
        self, status: str, request_id: int | None = None, **_: Any
    ) -> call_result.FirmwareStatusNotification:
        if news := firmware_news(status, request_id):
            await self.station.apply(news)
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

    async def command(self, command_id: UUID, command: Command | UpdateFirmware) -> str:
        match command:
            case StartCharging():
                return await self._ask(
                    call.RequestStartTransaction(
                        id_token=IdTokenType(
                            id_token=card_number(command_id), type=IdTokenEnumType.central
                        ),
                        # The station names it again when the session starts.
                        remote_start_id=command_id.int & 0x7FFFFFFF,
                        evse_id=command.evse,
                    )
                )
            case Unlock():
                return await self._ask(
                    call.UnlockConnector(evse_id=command.evse, connector_id=command.connector)
                )
            case Restart():
                reset = ResetEnumType.immediate if command.at_once else ResetEnumType.on_idle
                return await self._ask(call.Reset(type=reset))
            case SetAvailability():
                on = OperationalStatusEnumType.operative
                off = OperationalStatusEnumType.inoperative
                return await self._ask(
                    call.ChangeAvailability(
                        operational_status=on if command.available else off,
                        evse=EVSEType(id=command.evse) if command.evse else None,
                    )
                )
            case UpdateFirmware():
                return await self._ask(
                    call.UpdateFirmware(
                        request_id=firmware_number(command_id),
                        firmware=FirmwareType(location=command.address, retrieve_date_time=now()),
                    )
                )
            case _:
                raise AssertionError(f"stop() stops sessions, not {command_id}")

    async def _settings(self, *names: tuple[str, str]) -> dict[tuple[str, str], str | None]:
        """The settings that the station knows, by component and variable."""
        answer = await self._request(
            call.GetVariables(
                get_variable_data=[
                    GetVariableDataType(
                        component=ComponentType(name=component), variable=VariableType(name=name)
                    )
                    for component, name in names
                ]
            )
        )
        return {
            (entry["component"]["name"], entry["variable"]["name"]): entry.get("attribute_value")
            for entry in answer.get_variable_result
            if entry["attribute_status"] == GetVariableStatusEnumType.accepted
        }

    async def prepare_card_list(self) -> int | None:
        settings = await self._settings(*LIST_SWITCHES, LIST_ITEMS)
        if LIST_ITEMS not in settings:
            return None
        off = [switch for switch in LIST_SWITCHES if str(settings.get(switch)).lower() == "false"]
        if off:
            await self._request(
                call.SetVariables(
                    set_variable_data=[
                        SetVariableDataType(
                            attribute_value="true",
                            component=ComponentType(name=component),
                            variable=VariableType(name=name),
                        )
                        for component, name in off
                    ]
                )
            )
        return items_at_once(settings[LIST_ITEMS])

    async def read_settings(self, names: Sequence[str]) -> dict[str, str | None]:
        found: dict[str, str | None] = {}
        known = {name: parts for name in names if (parts := _component_and_variable(name))}
        for some in batched(known.items(), SETTINGS_AT_ONCE, strict=False):
            answer = await self._settings(*(parts for _, parts in some))
            # Upper and lower case don't matter in OCPP, so the station may write it differently.
            said = {f"{one}.{other}".lower(): value for (one, other), value in answer.items()}
            found |= {name: said[name.lower()] for name, _ in some if name.lower() in said}
        return found

    async def change_setting(self, name: str, value: str) -> str:
        parts = _component_and_variable(name)
        if parts is None:
            return "UnknownVariable"
        answer = await self._request(
            call.SetVariables(
                set_variable_data=[
                    SetVariableDataType(
                        attribute_value=value,
                        component=ComponentType(name=parts[0]),
                        variable=VariableType(name=parts[1]),
                    )
                ]
            )
        )
        return str(answer.set_variable_result[0]["attribute_status"])

    def listable(self, cards: Sequence[Card]) -> Sequence[Card]:
        return cards

    async def send_cards(self, number: int, cards: Sequence[Card], *, first: bool) -> str:
        return await self._ask(
            call.SendLocalList(
                version_number=number,
                update_type=UpdateEnumType.full if first else UpdateEnumType.differential,
                local_authorization_list=[
                    AuthorizationData(
                        id_token=_token(card),
                        id_token_info=_info(judge(card)),
                    )
                    for card in cards
                ]
                or None,
            )
        )

    async def stop(self, transaction_id: str) -> str:
        return await self._ask(call.RequestStopTransaction(transaction_id=transaction_id))

    async def reserve(self, number: int, evse: int, card: Card, until: datetime) -> str:
        return await self._ask(
            call.ReserveNow(
                id=number,
                expiry_date_time=format_time(until),
                id_token=_token(card),
                evse_id=evse,
            )
        )

    async def cancel_reservation(self, number: int) -> str:
        return await self._ask(call.CancelReservation(reservation_id=number))

    async def set_limit(self, limit: Limit, phases: int) -> str:
        in_watts, most = await self._limit(limit.amps, phases)
        return await self._ask(
            call.SetChargingProfile(
                evse_id=limit.evse,
                charging_profile=ChargingProfileType(
                    id=limit_id(limit.evse, limit.kind),
                    stack_level=LEVELS[limit.kind],
                    charging_profile_purpose=ChargingProfilePurposeEnumType.tx_default_profile,
                    charging_profile_kind=ChargingProfileKindEnumType.absolute,
                    valid_to=format_time(limit.until) if limit.until else None,
                    charging_schedule=[
                        ChargingScheduleType(
                            id=1,
                            charging_rate_unit=ChargingRateUnitEnumType.watts
                            if in_watts
                            else ChargingRateUnitEnumType.amps,
                            start_schedule=limit_start(),
                            charging_schedule_period=[ChargingSchedulePeriodType(0, most)],
                        )
                    ],
                ),
            )
        )

    async def clear_limit(self, evse: int, kind: Kind) -> str:
        return await self._ask(call.ClearChargingProfile(charging_profile_id=limit_id(evse, kind)))

    # Certificates for ISO 15118

    takes_certificates = True

    async def installed_certificates(self) -> set[str]:
        answer = await self._request(
            call.GetInstalledCertificateIds(
                certificate_type=[
                    GetCertificateIdUseEnumType.v2g_root_certificate,
                    GetCertificateIdUseEnumType.mo_root_certificate,
                    GetCertificateIdUseEnumType.v2g_certificate_chain,
                ]
            )
        )
        # Without any, the station says that it has found nothing.
        found = [one["certificate_hash_data"] for one in answer.certificate_hash_data_chain or []]
        return {one["serial_number"].lower().lstrip("0") for one in found}

    async def install_root(self, certificate: str, *, of_contracts: bool) -> str:
        kinds = InstallCertificateUseEnumType
        use = kinds.mo_root_certificate if of_contracts else kinds.v2g_root_certificate
        return await self._ask(
            call.InstallCertificate(certificate_type=use, certificate=certificate)
        )

    async def have_it_ask(self) -> str:
        message = MessageTriggerEnumType.sign_v2g_certificate
        return await self._ask(call.TriggerMessage(requested_message=message))

    async def bring_certificate(self, chain: str) -> str:
        use = CertificateSigningUseEnumType.v2g_certificate
        return await self._ask(
            call.CertificateSigned(certificate_chain=chain, certificate_type=use)
        )

    @on(Action.sign_certificate)
    async def wants_certificate(
        self, certificate_type: str | None = None, **_: Any
    ) -> call_result.SignCertificate:
        """Only for ISO 15118. Stations sign in with a password, so they need none for that."""
        wanted = certificate_type == CertificateSigningUseEnumType.v2g_certificate
        does = wanted and await self.may_certify()
        return call_result.SignCertificate(
            status=GenericStatusEnumType.accepted if does else GenericStatusEnumType.rejected
        )

    @after(Action.sign_certificate)
    async def bring_what_it_wants(
        self, csr: str, certificate_type: str | None = None, **_: Any
    ) -> None:
        if certificate_type == CertificateSigningUseEnumType.v2g_certificate:
            await self.certify(csr)

    async def _limit_units(self) -> str | None:
        return (await self._settings(LIMIT_UNITS)).get(LIMIT_UNITS)
