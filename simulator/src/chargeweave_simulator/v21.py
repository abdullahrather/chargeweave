"""OCPP 2.1, which has all the messages of 2.0.1, and more in some of them."""

from datetime import datetime
from typing import Any

from ocpp.routing import on
from ocpp.v21 import call, call_result
from ocpp.v21.datatypes import ChargingNeedsType, IdTokenType, V2XChargingParametersType
from ocpp.v21.enums import (
    Action,
    ChargingProfileStatusEnumType,
    EnergyTransferModeEnumType,
)
from websockets.typing import Subprotocol

from chargeweave_simulator.station import Order, Reading, Session
from chargeweave_simulator.v201 import Talk201

BOTH_WAYS = {EnergyTransferModeEnumType.ac_bpt, EnergyTransferModeEnumType.dc_bpt}


class Talk21(Talk201):
    subprotocol = Subprotocol("ocpp2.1")
    # What the library checks the messages against.
    _call = call
    _call_result = call_result
    _ocpp_version = "2.1"  # type: ignore[assignment]

    async def authorised(self, card: str) -> bool:
        answer = await self.ask(
            call.Authorize(id_token=IdTokenType(id_token=card, type="ISO14443"))
        )
        # Unless the server says more, cars may only charge.
        allowed = BOTH_WAYS & set(answer.allowed_energy_transfer or ())
        (self.station.both_ways.add if allowed else self.station.both_ways.discard)(card)
        return bool(answer.id_token_info["status"] == "Accepted")

    async def started(self, session: Session, reading: Reading) -> bool:
        accepted = await super().started(session, reading)
        settings, car = self.station.settings, session.point.car
        if accepted and car and settings.both_ways and session.card in self.station.both_ways:
            most = car.gives(settings.power_w, dc=settings.dc)
            mode = EnergyTransferModeEnumType.dc_bpt if settings.dc else None
            await self.ask(
                call.NotifyEVChargingNeeds(
                    evse_id=session.point.evse,
                    charging_needs=ChargingNeedsType(
                        requested_energy_transfer=mode or EnergyTransferModeEnumType.ac_bpt,
                        v2x_charging_parameters=V2XChargingParametersType(
                            max_discharge_power=round(most)
                        ),
                    ),
                )
            )
        return accepted

    @on(Action.set_charging_profile)
    def set_charging_profile(
        self, evse_id: int, charging_profile: dict[str, Any], **more: Any
    ) -> Any:
        if charging_profile["charging_profile_purpose"] != "TxProfile":
            return super().set_charging_profile(evse_id, charging_profile, **more)
        [schedule] = charging_profile["charging_schedule"]
        [period] = schedule["charging_schedule_period"]
        watts = -float(period.get("setpoint") or 0)
        done = (
            period.get("operation_mode") == "CentralSetpoint"
            and schedule["charging_rate_unit"] == "W"
            and watts > 0
            and self.station.set_order(
                evse_id,
                Order(
                    charging_profile["id"],
                    charging_profile["transaction_id"],
                    watts,
                    datetime.fromisoformat(charging_profile["valid_to"]),
                    charging_profile["max_offline_duration"],
                ),
            )
        )
        status = ChargingProfileStatusEnumType
        return call_result.SetChargingProfile(status.accepted if done else status.rejected)

    @on(Action.clear_charging_profile)
    def clear_charging_profile(self, charging_profile_id: int | None = None, **more: Any) -> Any:
        if charging_profile_id is not None and self.station.forget_order(charging_profile_id):
            return call_result.ClearChargingProfile("Accepted")  # type: ignore[arg-type]
        return super().clear_charging_profile(charging_profile_id, **more)
