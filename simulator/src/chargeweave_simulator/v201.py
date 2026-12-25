"""OCPP 2.0.1."""

from datetime import datetime
from typing import Any

from ocpp.routing import on
from ocpp.v201 import ChargePoint, call, call_result
from ocpp.v201.datatypes import (
    CertificateHashDataChainType,
    CertificateHashDataType,
    ChargingStationType,
    EVSEType,
    GetVariableResultType,
    IdTokenType,
    MeterValueType,
    SampledValueType,
    SetVariableResultType,
    TransactionType,
    UnitOfMeasureType,
)
from ocpp.v201.enums import (
    Action,
    BootReasonEnumType,
    CancelReservationStatusEnumType,
    CertificateSignedStatusEnumType,
    CertificateSigningUseEnumType,
    ChangeAvailabilityStatusEnumType,
    ChargingProfileStatusEnumType,
    ChargingStateEnumType,
    ClearChargingProfileStatusEnumType,
    ConnectorStatusEnumType,
    FirmwareStatusEnumType,
    GetCertificateIdUseEnumType,
    GetInstalledCertificateStatusEnumType,
    GetVariableStatusEnumType,
    HashAlgorithmEnumType,
    IdTokenEnumType,
    InstallCertificateStatusEnumType,
    InstallCertificateUseEnumType,
    MeasurandEnumType,
    MessageTriggerEnumType,
    PhaseEnumType,
    ReasonEnumType,
    RequestStartStopStatusEnumType,
    ReservationUpdateStatusEnumType,
    ReserveNowStatusEnumType,
    ResetStatusEnumType,
    SendLocalListStatusEnumType,
    SetVariableStatusEnumType,
    TransactionEventEnumType,
    TriggerMessageStatusEnumType,
    TriggerReasonEnumType,
    UnlockStatusEnumType,
    UpdateFirmwareStatusEnumType,
)
from websockets.typing import Subprotocol

from chargeweave_simulator.certificates import Name
from chargeweave_simulator.station import Reading, Reservation, Session, Status, Talk

# The settings about the list of cards, as component and variable.
LIST_SWITCHES = (
    ("LocalAuthListCtrlr", "Enabled"),
    ("AuthCtrlr", "LocalAuthorizeOffline"),
)
LIST_ITEMS = ("LocalAuthListCtrlr", "ItemsPerMessage")
LIMIT_UNITS = ("SmartChargingCtrlr", "RateUnit")
# What the settings in station.py are called here.
CONFIGURATION = {
    ("OCPPCommCtrlr", "HeartbeatInterval"): "HeartbeatInterval",
    ("SampledDataCtrlr", "TxUpdatedInterval"): "MeterValueSampleInterval",
}
# How long a list of cards may be in one message.
CARDS_AT_ONCE = 10

CHARGING_STATES: dict[Status, ChargingStateEnumType] = {
    "charging": ChargingStateEnumType.charging,
    "suspended_by_car": ChargingStateEnumType.suspended_ev,
    "suspended_by_station": ChargingStateEnumType.suspended_evse,
    "preparing": ChargingStateEnumType.ev_connected,
    "finishing": ChargingStateEnumType.ev_connected,
}
# Why the message is sent, for the reasons a session ends.
TRIGGERS = {
    "EVDisconnected": TriggerReasonEnumType.ev_communication_lost,
    "Remote": TriggerReasonEnumType.remote_stop,
    "ImmediateReset": TriggerReasonEnumType.reset_command,
    "DeAuthorized": TriggerReasonEnumType.deauthorized,
    "Other": TriggerReasonEnumType.abnormal_condition,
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
                    firmware_version=self.station.firmware,
                ),
                reason=BootReasonEnumType.power_up,
            )
        )
        self.station.clock.set(answer.current_time)
        return answer.status == "Accepted", answer.interval

    async def heartbeat(self) -> None:
        answer = await self.ask(call.Heartbeat())
        self.station.clock.set(answer.current_time)

    async def status(self, evse: int, status: Status) -> None:
        known: dict[Status, ConnectorStatusEnumType] = {
            "available": ConnectorStatusEnumType.available,
            "reserved": ConnectorStatusEnumType.reserved,
            "unavailable": ConnectorStatusEnumType.unavailable,
            "faulted": ConnectorStatusEnumType.faulted,
        }
        await self.ask(
            call.StatusNotification(
                timestamp=self.station.clock.now().isoformat(),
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
        if reading.returned_wh is not None and reading.returned_w is not None:
            energy = MeasurandEnumType.energy_active_export_register
            values.append(_sample(reading.returned_wh, energy, "Wh"))
            values.append(_sample(reading.returned_w, MeasurandEnumType.power_active_export, "W"))
        if reading.soc is not None:
            values.append(_sample(reading.soc, MeasurandEnumType.soc, "Percent"))
        values += [
            _sample(amps, MeasurandEnumType.current_import, "A", PhaseEnumType(f"L{phase}"))
            for phase, amps in enumerate(reading.amps, 1)
        ]
        return await self.ask(
            call.TransactionEvent(
                event_type=kind,
                timestamp=reading.at.isoformat(),
                trigger_reason=trigger,
                seq_no=reading.number,
                offline=reading.offline,
                transaction_info=TransactionType(
                    transaction_id=session.id,
                    charging_state=CHARGING_STATES.get(reading.status),
                    stopped_reason=ReasonEnumType(reason) if reason else None,
                    remote_start_id=session.remote_start_id,
                ),
                evse=EVSEType(id=session.point.evse, connector_id=1),
                reservation_id=session.reservation,
                meter_value=[
                    MeterValueType(timestamp=reading.at.isoformat(), sampled_value=values)
                ],
                id_token=(
                    IdTokenType(id_token=card, type=IdTokenEnumType.iso14443) if card else None
                ),
            )
        )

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

    # Reservations

    @on(Action.reserve_now)
    def reserve_now(
        self,
        id: int,
        expiry_date_time: str,
        id_token: dict[str, Any],
        evse_id: int | None = None,
        **_: Any,
    ) -> call_result.ReserveNow:
        until = datetime.fromisoformat(expiry_date_time)
        return call_result.ReserveNow(
            ReserveNowStatusEnumType(
                self.station.reserve(evse_id, Reservation(id, id_token["id_token"], until))
            )
        )

    @on(Action.cancel_reservation)
    def cancel_reservation(self, reservation_id: int) -> call_result.CancelReservation:
        return call_result.CancelReservation(
            CancelReservationStatusEnumType(self.station.cancel_reservation(reservation_id))
        )

    async def reservation_expired(self, number: int) -> None:
        await self.ask(
            call.ReservationStatusUpdate(
                reservation_id=number,
                reservation_update_status=ReservationUpdateStatusEnumType.expired,
            )
        )

    # The list of cards

    @on(Action.get_variables)
    def get_variables(self, get_variable_data: list[dict[str, Any]]) -> call_result.GetVariables:
        on = "true" if self.station.card_list_on else "false"
        known = dict.fromkeys(LIST_SWITCHES, on) | {LIST_ITEMS: str(CARDS_AT_ONCE)}
        known |= {name: self.station.configuration[ours] for name, ours in CONFIGURATION.items()}
        if self.station.settings.limits_in:
            known[LIMIT_UNITS] = self.station.settings.limits_in
        results = []
        for asked in get_variable_data:
            value = known.get((asked["component"]["name"], asked["variable"]["name"]))
            results.append(
                GetVariableResultType(
                    attribute_status=GetVariableStatusEnumType.unknown_component
                    if value is None
                    else GetVariableStatusEnumType.accepted,
                    component=asked["component"],
                    variable=asked["variable"],
                    attribute_value=value,
                )
            )
        return call_result.GetVariables(get_variable_result=results)

    @on(Action.set_variables)
    def set_variables(self, set_variable_data: list[dict[str, Any]]) -> call_result.SetVariables:
        results = []
        for asked in set_variable_data:
            name = (asked["component"]["name"], asked["variable"]["name"])
            known = name in LIST_SWITCHES or name in CONFIGURATION
            if name in LIST_SWITCHES:
                self.station.card_list_on = asked["attribute_value"] == "true"
            elif name in CONFIGURATION:
                self.station.configuration[CONFIGURATION[name]] = asked["attribute_value"]
            results.append(
                SetVariableResultType(
                    attribute_status=SetVariableStatusEnumType.accepted
                    if known
                    else SetVariableStatusEnumType.unknown_component,
                    component=asked["component"],
                    variable=asked["variable"],
                )
            )
        return call_result.SetVariables(set_variable_result=results)

    @on(Action.send_local_list)
    def send_local_list(
        self,
        version_number: int,
        update_type: str,
        local_authorization_list: list[dict[str, Any]] | None = None,
        **_: Any,
    ) -> call_result.SendLocalList:
        cards = {}
        for entry in local_authorization_list or []:
            info = entry["id_token_info"]
            if info["status"] == "Accepted":
                until = info.get("cache_expiry_date_time")
                cards[entry["id_token"]["id_token"].upper()] = until and datetime.fromisoformat(
                    until
                )
        verdict = self.station.take_card_list(version_number, cards, full=update_type == "Full")
        return call_result.SendLocalList(SendLocalListStatusEnumType(verdict))

    # Limits

    @on(Action.set_charging_profile)
    def set_charging_profile(
        self, evse_id: int, charging_profile: dict[str, Any], **_: Any
    ) -> call_result.SetChargingProfile:
        [schedule] = charging_profile["charging_schedule"]
        done = self.take_limit(evse_id, charging_profile["id"], charging_profile, schedule)
        return call_result.SetChargingProfile(
            ChargingProfileStatusEnumType.accepted
            if done
            else ChargingProfileStatusEnumType.rejected
        )

    @on(Action.clear_charging_profile)
    def clear_charging_profile(
        self, charging_profile_id: int | None = None, **_: Any
    ) -> call_result.ClearChargingProfile:
        done = charging_profile_id is not None and self.station.forget_limit(charging_profile_id)
        return call_result.ClearChargingProfile(
            ClearChargingProfileStatusEnumType.accepted
            if done
            else ClearChargingProfileStatusEnumType.unknown
        )

    # Certificates for Plug and Charge

    @on(Action.get_installed_certificate_ids)
    def installed_certificates(
        self, certificate_type: list[str] | None = None, **_: Any
    ) -> call_result.GetInstalledCertificateIds:
        kinds, mine = GetCertificateIdUseEnumType, self.station.certificates
        found = [(kinds.v2g_root_certificate, [name]) for name in mine.names_of_roots()]
        if names := mine.names_of_chain():
            found.append((kinds.v2g_certificate_chain, names))
        asked = [one for one in found if certificate_type is None or one[0] in certificate_type]
        status = GetInstalledCertificateStatusEnumType
        if not asked:
            return call_result.GetInstalledCertificateIds(status.notFound)
        return call_result.GetInstalledCertificateIds(
            status.accepted,
            certificate_hash_data_chain=[
                CertificateHashDataChainType(
                    certificate_type=kind,
                    certificate_hash_data=_hashes(names[0]),
                    child_certificate_hash_data=[_hashes(name) for name in names[1:]] or None,
                )
                for kind, names in asked
            ],
        )

    @on(Action.install_certificate)
    def install_certificate(
        self, certificate_type: str, certificate: str, **_: Any
    ) -> call_result.InstallCertificate:
        # It has no use for the others.
        done = (
            certificate_type == InstallCertificateUseEnumType.v2g_root_certificate
            and self.station.certificates.add_root(certificate)
        )
        status = InstallCertificateStatusEnumType
        return call_result.InstallCertificate(status.accepted if done else status.rejected)

    @on(Action.trigger_message)
    def trigger_message(self, requested_message: str, **_: Any) -> call_result.TriggerMessage:
        status = TriggerMessageStatusEnumType
        if requested_message != MessageTriggerEnumType.sign_v2g_certificate:
            return call_result.TriggerMessage(status.not_implemented)
        self.station.ask_for_certificate()
        return call_result.TriggerMessage(status.accepted)

    async def wants_certificate(self) -> None:
        # Without a yes no certificate comes, and the station goes on without one.
        await self.ask(
            call.SignCertificate(
                csr=self.station.certificates.request(self.station.identity),
                certificate_type=CertificateSigningUseEnumType.v2g_certificate,
            )
        )

    @on(Action.certificate_signed)
    def certificate_signed(
        self, certificate_chain: str, certificate_type: str | None = None, **_: Any
    ) -> call_result.CertificateSigned:
        done = (
            certificate_type == CertificateSigningUseEnumType.v2g_certificate
            and self.station.certificates.take(certificate_chain, self.station.clock.now())
        )
        status = CertificateSignedStatusEnumType
        return call_result.CertificateSigned(status.accepted if done else status.rejected)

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

    @on(Action.update_firmware)
    def update_firmware(
        self, request_id: int, firmware: dict[str, Any], **_: Any
    ) -> call_result.UpdateFirmware:
        answer = self.station.update(firmware["location"], request_id)
        return call_result.UpdateFirmware(UpdateFirmwareStatusEnumType(answer))

    async def updating(self, status: str, number: int | None) -> None:
        await self.ask(
            call.FirmwareStatusNotification(
                status=FirmwareStatusEnumType(status), request_id=number
            )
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


def _hashes(name: Name) -> CertificateHashDataType:
    return CertificateHashDataType(
        hash_algorithm=HashAlgorithmEnumType.sha256,
        issuer_name_hash=name.issuer,
        issuer_key_hash=name.issuer_key,
        serial_number=name.serial,
    )


def _sample(
    value: float, measurand: MeasurandEnumType, unit: str, phase: PhaseEnumType | None = None
) -> SampledValueType:
    return SampledValueType(
        value=value,
        measurand=measurand,
        phase=phase,
        unit_of_measure=UnitOfMeasureType(unit=unit),
    )
