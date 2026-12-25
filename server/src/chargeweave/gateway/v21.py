"""OCPP 2.1, which has all the messages of 2.0.1, and more in some of them."""

from ocpp.v21 import call, call_result

from chargeweave.gateway.v201 import Link201


class Link21(Link201):
    # What the library checks the messages against.
    _call = call
    _call_result = call_result
    _ocpp_version = "2.1"  # type: ignore[assignment]
