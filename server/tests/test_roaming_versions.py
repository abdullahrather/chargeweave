"""OCPI 2.3.0 next to 2.2.1."""

import base64
from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave.roaming.fetching import Reader
from chargeweave.roaming.versions import spoken, understood

from .conftest import Api
from .test_partners import Network, join, ocpi
from .test_roaming_elsewhere import AT, LOCATION, TARIFF, Friend, friend, one, two
from .test_roaming_own_cards import card
from .test_roaming_pull import PRICES as OUR_PRICES
from .test_roaming_pull import site, station
from .test_roaming_their_bills import BILL, PRICES, SESSION, bills

__all__ = ["friend", "one", "two"]

NEW = "2.3.0"


def tariff(price: float, vat: float | None, included: str, **more: Any) -> dict[str, Any]:
    part = {"type": "ENERGY", "price": price, "step_size": 1}
    part |= {} if vat is None else {"vat": vat}
    return {
        **TARIFF,
        "elements": [{"price_components": [part]}],
        "tax_included": included,
        **more,
    }


def component(translated: Any) -> Any:
    [element] = translated["elements"]
    [part] = element["price_components"]
    return part


def test_what_we_say_can_be_understood() -> None:
    said = {
        "total_cost": {"excl_vat": 10.0, "incl_vat": 11.9},
        "total_time_cost": {"excl_vat": 1.0},
        "total_energy_cost": {"excl_vat": 1.5, "incl_vat": 1.5},
        "tariffs": [{**PRICES, "min_price": {"excl_vat": 0.5, "incl_vat": 0.6}}],
    }
    new = spoken(NEW, said)
    assert new["total_cost"] == {"before_taxes": 10.0, "taxes": [{"name": "VAT", "amount": 1.9}]}
    assert new["total_time_cost"] == {"before_taxes": 1.0, "taxes": []}
    [prices] = new["tariffs"]
    assert prices["min_price"] == {"before_taxes": 0.5, "after_taxes": 0.6}
    assert prices["tax_included"] == "NO"
    assert understood(NEW, new)["total_cost"] == said["total_cost"]
    assert understood(NEW, new)["total_energy_cost"] == said["total_energy_cost"]
    assert spoken("2.2.1", said) is understood("2.2.1", said) is said


def test_taxes_of_several_kinds() -> None:
    taxes = [{"name": "GST", "percentage": 5, "amount": 0.1}, {"name": "QST", "amount": 0.2}]
    assert understood(NEW, {"before_taxes": 2, "taxes": taxes}) == {
        "excl_vat": 2,
        "incl_vat": 2.3,
    }


@pytest.mark.parametrize(
    ("said", "price", "vat", "unknown"),
    [
        (tariff(0.595, 19, "YES"), 0.5, 19, False),
        (tariff(0.5, 19, "NO"), 0.5, 19, False),
        (tariff(0.5, None, "NO"), 0.5, None, False),
        (tariff(0.5, None, "N/A"), 0.5, 0, False),
        (tariff(0.5, None, "YES"), 0.5, None, True),
        (tariff(0, None, "YES"), 0, None, False),
        # Nonsense must not become prices without tax.
        (tariff(0.5, -100, "YES"), 0.5, -100, True),
    ],
)
def test_prices_with_and_without_tax(
    said: Any, price: float, vat: float | None, unknown: bool
) -> None:
    translated = understood(NEW, said)
    part = component(translated)
    assert (part["price"], part.get("vat")) == (price, vat)
    assert translated.get("tax_unknown", False) is unknown


@pytest.mark.parametrize("wrong", [None, "x", 7, [], [None], {"price_components": 1}])
def test_nonsense_is_left_for_the_check(wrong: Any) -> None:
    said = {"elements": wrong, "tax_included": "YES", "total": {"before_taxes": "x", "taxes": [1]}}
    assert understood(NEW, said)["total"] == {"before_taxes": "x", "taxes": [1]}


def at(api: Api, version: str, method: str, path: str, body: Any = None) -> tuple[int, Any]:
    answer = api._client.request(
        method,
        f"/ocpi/{version}/{path}",
        headers={"Authorization": f"Token {base64.b64encode(b'ours').decode()}"},
        json=body,
    )
    said = answer.json()
    return said["status_code"], said.get("data")


def test_each_version_has_its_own_words(api: Api, friend: Friend, owner: Engine) -> None:
    path = "yours/tariffs/DE/TWO/T1"
    assert at(api, NEW, "PUT", path, tariff(0.595, 19, "YES")) == (1000, None)
    code, old = at(api, "2.2.1", "GET", path)
    assert (code, component(old)["price"], "tax_included" in old) == (1000, 0.5, False)
    code, new = at(api, NEW, "GET", path)
    assert (code, component(new)["price"], new["tax_included"]) == (1000, 0.5, "NO")

    friend.look()
    total = {"before_taxes": 10.0, "taxes": [{"name": "VAT", "percentage": 19.0, "amount": 1.9}]}
    prices = tariff(0.595, 19, "YES")
    bill = {**BILL, "tariffs": [prices], "total_cost": total}
    assert at(api, NEW, "POST", "yours/cdrs", bill)[0] == 1000
    unsure = {**bill, "id": "B2", "tariffs": [tariff(0.595, None, "YES")]}
    assert at(api, NEW, "POST", "yours/cdrs", unsure)[0] == 1000
    first, second = bills(owner)
    assert (first.problems, float(first.expected_net), float(first.net)) == (["card"], 10, 10)
    assert (second.expected_net, second.unchecked) == (None, "tax")


def test_where_a_bill_is(api: Api, friend: Friend) -> None:
    total = {"before_taxes": 10.0, "taxes": []}
    answer = api._client.post(
        f"/ocpi/{NEW}/yours/cdrs",
        headers={"Authorization": f"Token {base64.b64encode(b'ours').decode()}"},
        json={**BILL, "tariffs": [], "total_cost": total},
    )
    place = answer.headers["Location"].removeprefix("http://partners.test/ocpi/")
    assert place.startswith(f"{NEW}/yours/cdrs/")
    version, _, path = place.partition("/")
    assert at(api, version, "GET", path)[1]["total_cost"] == total


def test_a_session_changes_in_the_new_version(api: Api, friend: Friend) -> None:
    path = "yours/sessions/DE/TWO/S1"
    session = {**SESSION, "total_cost": {"before_taxes": 1.0}}
    assert at(api, NEW, "PUT", path, session)[0] == 1000
    changes = {"total_cost": {"before_taxes": 2.0}, "last_updated": SESSION["last_updated"]}
    assert at(api, NEW, "PATCH", path, changes)[0] == 1000
    assert at(api, "2.2.1", "GET", path)[1]["total_cost"] == {"excl_vat": 2.0}


def test_a_partner_chooses_the_version(api: Api, one: Network, two: Network) -> None:
    _, invitation = one.invite("Two")
    code, found = ocpi(api, "GET", "/versions", invitation)
    assert code == 200
    assert [version["version"] for version in found["data"]] == [NEW, "2.2.1"]
    # Two speaks both as well, but it comes to the older one.
    url, theirs = two.invite("One")
    role = {"role": "CPO", "party_id": "ABC", "country_code": "DE"}
    credentials = {
        "token": theirs,
        "url": url,
        "roles": [{**role, "business_details": {"name": "Two"}}],
    }
    assert ocpi(api, "POST", "/2.2.1/credentials", invitation, credentials)[0] == 200
    [partner] = one.partners()
    assert (partner["state"], partner["version"]) == ("connected", "2.2.1")


@pytest.mark.parametrize("version", [NEW, "2.2.1"])
def test_two_of_our_own_kind_understand_each_other(
    api: Api, owner: Engine, one: Network, two: Network, version: str, monkeypatch: Any
) -> None:
    """Prices, places and cards, in both versions."""
    monkeypatch.setattr("chargeweave.roaming.handshake.Roaming.look", _look(version))
    prices = two.call("POST", "/price-lists", 201, name="Usual", prices=OUR_PRICES)
    two.call("PUT", "/usual-price-list", 204, price_list_id=prices["id"])
    station(two, owner, site(two))
    card(one)
    assert join(one, two)["version"] == version
    portal = api._client.portal
    assert portal
    portal.call(Reader(api._app.state.sessions, api._app.state.roaming).go_on)
    with owner.connect() as db:
        query = "SELECT body FROM partner_objects WHERE kind = 'tariff'"
        [found] = db.execute(text(query)).scalars()
        [token] = db.execute(text("SELECT uid FROM partner_tokens")).scalars()
        [place] = db.execute(
            text("SELECT body FROM partner_objects WHERE kind = 'location'")
        ).scalars()
    assert token == "04A1B2C3"
    assert place["evses"][0]["connectors"][0]["tariff_ids"] == [found["id"]]
    assert found["elements"][0]["price_components"][0]["vat"] == OUR_PRICES["tax_percent"]
    assert found["tax_unknown"] is False


def _look(version: str) -> Any:
    from chargeweave.roaming.handshake import Roaming

    look = Roaming.look

    async def only(self: Roaming, url: str, token: str, among: Any = None) -> Any:
        return await look(self, url, token, [version])

    return only


def test_a_car_that_says_who_pays(api: Api, friend: Friend) -> None:
    token = {
        "country_code": "DE",
        "party_id": "TWO",
        "uid": "DE-TWO-C1",
        "type": "EMAID",
        "contract_id": "DE-TWO-C1",
        "issuer": "Two",
        "valid": True,
        "whitelist": "ALWAYS",
        "last_updated": AT,
    }
    assert at(api, NEW, "PUT", "tokens/DE/TWO/DE-TWO-C1?type=EMAID", token)[0] == 1000
    assert at(api, NEW, "PUT", "yours/locations/DE/TWO/Loc1", LOCATION)[0] == 1000
