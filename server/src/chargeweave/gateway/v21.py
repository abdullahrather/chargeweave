"""OCPP 2.1, which has all the messages of 2.0.1, and more in some of them.

New here is that cars can give something back.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from ocpp.routing import on
from ocpp.v21 import call, call_result
from ocpp.v21.datatypes import (
    ChargingProfileType,
    ChargingSchedulePeriodType,
    ChargingScheduleType,
)
from ocpp.v21.enums import (
    Action,
    AuthorizeCertificateStatusEnumType,
    ChargingProfileKindEnumType,
    ChargingProfilePurposeEnumType,
    ChargingRateUnitEnumType,
    EnergyTransferModeEnumType,
    NotifyEVChargingNeedsStatusEnumType,
    OperationModeEnumType,
)

from chargeweave.gateway.events import CanReturn
from chargeweave.gateway.link import format_time, limit_start
from chargeweave.gateway.v201 import VERDICTS, Link201, number_of

# Without a word from here a station ends it after so many seconds.
MOST_OFFLINE = 60
# Beyond the numbers of the limits.
FIRST_ID = 1_000_000

# Naming any replaces "charging only", so all have to be there.
BOTH_WAYS = [
    EnergyTransferModeEnumType.ac_single_phase,
    EnergyTransferModeEnumType.ac_two_phase,
    EnergyTransferModeEnumType.ac_three_phase,
    EnergyTransferModeEnumType.dc,
    EnergyTransferModeEnumType.ac_bpt,
    EnergyTransferModeEnumType.dc_bpt,
]


class Link21(Link201):
    # What the library checks the messages against.
    _call = call
    _call_result = call_result
    _ocpp_version = "2.1"  # type: ignore[assignment]

    @on(Action.authorize)
    async def authorise(  # type: ignore[override]
        self,
        id_token: dict[str, Any],
        certificate: str | None = None,
        iso15118_certificate_hash_data: list[dict[str, Any]] | None = None,
        **_: Any,
    ) -> call_result.Authorize:
        verdict: Any
        verdict, state = await self._verdict_on_car(
            id_token, certificate, iso15118_certificate_hash_data
        )
        welcome = verdict.status == VERDICTS["accepted"]
        both = welcome and await self.station.may_give_back(number_of(id_token))
        return call_result.Authorize(
            id_token_info=verdict,
            certificate_status=state and AuthorizeCertificateStatusEnumType(state),
            allowed_energy_transfer=BOTH_WAYS if both else None,
        )

    @on(Action.notify_ev_charging_needs)
    async def needs(
        self, evse_id: int, charging_needs: dict[str, Any], **_: Any
    ) -> call_result.NotifyEVChargingNeeds:
        both_ways = charging_needs.get("v2x_charging_parameters") or {}
        # The first is the sum, unless the others are there too.
        names = ("max_discharge_power", "max_discharge_power_l2", "max_discharge_power_l3")
        watts = sum(abs(Decimal(str(both_ways.get(name) or 0))) for name in names)
        await self.station.apply(CanReturn(evse_id, Decimal(watts)))
        # When it charges is told with limits, not with an answer to this.
        return call_result.NotifyEVChargingNeeds(
            status=NotifyEVChargingNeedsStatusEnumType.no_charging_profile
        )

    async def give_back(self, evse: int, transaction_id: str, watts: int, until: datetime) -> str:
        period = ChargingSchedulePeriodType(
            0, operation_mode=OperationModeEnumType.central_setpoint, setpoint=-watts
        )
        return await self._ask(
            call.SetChargingProfile(
                evse_id=evse,
                charging_profile=ChargingProfileType(
                    id=FIRST_ID + evse,
                    stack_level=0,
                    transaction_id=transaction_id,
                    charging_profile_purpose=ChargingProfilePurposeEnumType.tx_profile,
                    charging_profile_kind=ChargingProfileKindEnumType.absolute,
                    valid_to=format_time(until),
                    max_offline_duration=MOST_OFFLINE,
                    charging_schedule=[
                        ChargingScheduleType(
                            id=1,
                            charging_rate_unit=ChargingRateUnitEnumType.w,
                            start_schedule=limit_start(),
                            charging_schedule_period=[period],
                        )
                    ],
                ),
            )
        )

    async def stop_giving(self, evse: int) -> str:
        return await self._ask(call.ClearChargingProfile(charging_profile_id=FIRST_ID + evse))
