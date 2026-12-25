"""OCPP 2.1, which has all the messages of 2.0.1, and more in some of them."""

from ocpp.v21 import call, call_result
from websockets.typing import Subprotocol

from chargeweave_simulator.v201 import Talk201


class Talk21(Talk201):
    subprotocol = Subprotocol("ocpp2.1")
    # What the library checks the messages against.
    _call = call
    _call_result = call_result
    _ocpp_version = "2.1"  # type: ignore[assignment]
