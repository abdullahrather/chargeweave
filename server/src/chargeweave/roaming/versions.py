"""The versions of OCPI that we speak. Inside, everything is as in 2.2.1.

2.3.0 writes amounts and taxes in another way. What else is new in it is optional, and partners that
speak it have to put up with fields that aren't there. Objects are translated wherever they are in
a message, because no other object has these fields.
"""

from decimal import Decimal, DecimalException
from typing import Any

# The best one first.
VERSIONS = ("2.3.0", "2.2.1")

type Json = Any

# Of a price without tax that was worked out from one with it. No bill is for so much that this
# would make a cent of a difference.
FINEST = Decimal("0.0000001")
LIMITS = ("min_price", "max_price")


def spoken(version: str | None, said: Json) -> Json:
    """What we have to say, in the partner's version."""
    return _new(said) if version == "2.3.0" else said


def understood(version: str | None, said: Json) -> Json:
    """What a partner said in its version, as we know it."""
    return _old(said) if version == "2.3.0" else said


def _new(said: Json) -> Json:
    if isinstance(said, list):
        return [_new(one) for one in said]
    if not isinstance(said, dict):
        return said
    new: dict[str, Any] = {
        name: _limit(value) if name in LIMITS and value else _new(value)
        for name, value in said.items()
    }
    if "excl_vat" in new:
        net: float = new.pop("excl_vat")
        gross: float | None = new.pop("incl_vat", None)
        taxes: list[Json] = []
        if gross is not None:
            taxes = [{"name": "VAT", "amount": _number(_decimal(gross) - _decimal(net))}]
        new = {"before_taxes": net, "taxes": taxes, **new}
    if "elements" in new:
        new["tax_included"] = "YES" if new.pop("tax_unknown", False) else "NO"
    return new


def _limit(price: dict[str, Any]) -> dict[str, Any]:
    gross = price.get("incl_vat")
    after = {} if gross is None else {"after_taxes": gross}
    return {"before_taxes": price["excl_vat"], **after}


def _old(said: Json) -> Json:
    if isinstance(said, list):
        return [_old(one) for one in said]
    if not isinstance(said, dict):
        return said
    old = {name: _old(value) for name, value in said.items()}
    try:
        if "before_taxes" in old:
            return _price(old)
        if "elements" in old:
            return _tariff(old)
    except DecimalException, TypeError, KeyError, AttributeError:
        # Something in it is wrong. Most of that is found when the whole is checked.
        return {**old, "tax_unknown": True} if "elements" in old else old
    return old


def _price(new: dict[str, Any]) -> dict[str, Any]:
    net, gross = new["before_taxes"], new.get("after_taxes")
    if gross is None and new.get("taxes"):
        taxes = sum(_decimal(tax["amount"]) for tax in new["taxes"])
        gross = _number(_decimal(net) + taxes)
    return {"excl_vat": net} | ({} if gross is None else {"incl_vat": gross})


def _tariff(new: dict[str, Any]) -> dict[str, Any]:
    taxes = new.get("tax_included")
    if taxes not in ("YES", "N/A"):
        return new
    parts = [part for element in new["elements"] for part in element["price_components"]]
    if taxes == "N/A":
        changed = {id(part): {**part, "vat": 0} for part in parts}
    elif any(part["price"] and part.get("vat") is None for part in parts):
        # Nobody can know the prices without it.
        return {**new, "tax_unknown": True}
    else:
        changed = {id(part): {**part, "price": _without_tax(part)} for part in parts}
    elements = [
        {**element, "price_components": [changed[id(part)] for part in element["price_components"]]}
        for element in new["elements"]
    ]
    return {**new, "elements": elements}


def _without_tax(part: dict[str, Any]) -> float:
    price = _decimal(part["price"]) / (1 + _decimal(part.get("vat") or 0) / 100)
    return _number(price.quantize(FINEST))


def _decimal(number: float) -> Decimal:
    return Decimal(str(number))


def _number(exact: Decimal) -> float:
    return float(exact)
