"""Contracts of cars: making them, and charging with them."""

import asyncio
import hashlib
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from sqlalchemy import text

from .test_certificates import openssl
from .test_configuration import call
from .test_gateway import Charger, Setup, sessions, setup
from .test_plug_and_charge import Station, heard, ready

__all__ = ["ready", "setup"]


@pytest.fixture
def on(ready: Setup) -> Setup:
    ready.api.post(f"{ready.base}/plug-and-charge", 201, ready.token)
    return ready


def add(setup: Setup, label: str = "Van 7", **more: Any) -> Any:
    return setup.api.post(f"{setup.base}/contracts", 201, setup.token, label=label, **more)


def hashes(chain: str, algorithm: str = "SHA256") -> list[dict[str, str]]:
    """As a station makes them of the chain, for asking whether its certificates still count."""
    certificates = x509.load_pem_x509_certificates(chain.encode())
    made = []
    for own, by in pairwise(certificates):
        key = by.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
        hashed = getattr(hashlib, algorithm.lower())
        made.append(
            {
                "hashAlgorithm": algorithm,
                "issuerNameHash": hashed(own.issuer.public_bytes()).hexdigest().upper(),
                "issuerKeyHash": hashed(key).hexdigest(),
                "serialNumber": f"{own.serial_number:040X}",
                "responderURL": "",
            }
        )
    return made


def asks(setup: Setup, number: str, version: str = "ocpp2.0.1", **proof: Any) -> tuple[str, Any]:
    """What a station hears that asks about the car."""
    said: list[Any] = []

    async def scenario() -> None:
        async with setup.connect(version) as socket:
            token = {"idToken": number, "type": "eMAID"}
            said.append(await Charger(socket).call("Authorize", {"idToken": token} | proof))

    setup.run(scenario)
    return said[0]["idTokenInfo"]["status"], said[0].get("certificateStatus")


def proofs(chain: str) -> list[dict[str, Any]]:
    return [
        {"certificate": chain},
        {"iso15118CertificateHashData": hashes(chain)},
        {"iso15118CertificateHashData": hashes(chain, "SHA384")},
    ]


def test_what_a_car_is_given(on: Setup, tmp_path: Path) -> None:
    made = add(on)
    number = made["card"]["number"]
    assert (len(number), number[:6]) == (14, "XXPNCC")
    for name in ("root", "certificate"):
        (tmp_path / name).write_text(made[name])
    chain = tmp_path / "certificate"
    checked = openssl(
        *("verify", "-x509_strict", "-CAfile", tmp_path / "root"), "-untrusted", chain, chain
    )
    assert checked.strip().endswith("OK")
    leaf = x509.load_pem_x509_certificate(made["certificate"].encode())
    key = serialization.load_pem_private_key(made["key"].encode(), None)
    assert key.public_key() == leaf.public_key()
    assert number in leaf.subject.rfc4514_string()
    [card, *_] = on.api.call("GET", f"{on.base}/cards", token=on.token)[1]
    assert card == made["card"]
    assert card["contract_ends_at"] == card["expires_at"]
    with on.owner.connect() as db:
        rows = db.execute(text("SELECT to_jsonb(c)::text FROM cards c")).scalars()
        assert not any("PRIVATE" in row for row in rows)


def test_the_number_names_the_network(on: Setup) -> None:
    party = {"country": "DE", "party": "NLD"}
    assert on.api.call("PUT", f"{on.base}/roaming", party, on.token)[0] == 200
    assert add(on)["card"]["number"].startswith("DENLDC")


@pytest.mark.parametrize("version", ["ocpp2.0.1", "ocpp2.1"])
def test_a_car_charges_with_its_contract(on: Setup, version: str) -> None:
    made = add(on)
    number, chain = made["card"]["number"], made["certificate"]
    for proof in proofs(chain):
        assert asks(on, number, version, **proof) == ("Accepted", "Accepted")
    # Written as some do, with a digit at the end that checks the rest.
    dashed = f"{number[:2]}-{number[2:5]}-{number[5:]}-X"
    assert asks(on, dashed, version, certificate=chain) == ("Accepted", "Accepted")

    async def scenario() -> None:
        async with on.connect(version) as socket:
            event = {
                "eventType": "Started",
                "timestamp": "2026-12-23T10:00:00Z",
                "triggerReason": "Authorized",
                "seqNo": 0,
                "transactionInfo": {"transactionId": "tx-1"},
                "evse": {"id": 1, "connectorId": 1},
                "idToken": {"idToken": dashed, "type": "eMAID"},
            }
            answer = await Charger(socket).call("TransactionEvent", event)
            assert answer["idTokenInfo"]["status"] == "Accepted"
        [session] = await sessions(on)
        assert session["card"] == "Van 7"

    on.run(scenario)


def test_what_does_not_count(on: Setup) -> None:
    made, other = add(on), add(on, "Van 8")
    number, chain = made["card"]["number"], made["certificate"]
    # Knowing the number isn't enough, and neither is another car's certificate.
    assert asks(on, number) == ("Invalid", "NoCertificateAvailable")
    assert asks(on, number, certificate=other["certificate"]) == ("Invalid", "CertChainError")
    assert asks(on, number, iso15118CertificateHashData=hashes(other["certificate"])) == (
        "Invalid",
        "CertificateRevoked",
    )
    assert asks(on, number, certificate="nonsense") == ("Invalid", "CertChainError")

    renew = f"{on.base}/contracts/{made['card']['id']}/renew"
    again = on.api.post(renew, 200, on.token)
    assert again["card"]["number"] == number
    for proof in proofs(chain):
        assert asks(on, number, **proof) == ("Invalid", "CertificateRevoked")
    assert asks(on, number, certificate=again["certificate"]) == ("Accepted", "Accepted")

    card = f"{on.base}/cards/{made['card']['id']}"
    status, _ = on.api.call("PUT", card, {"label": "Van 7", "blocked": True}, on.token)
    assert status == 200
    for proof in proofs(again["certificate"]):
        assert asks(on, number, **proof) == ("Blocked", "ContractCancelled")
    assert on.api.call("DELETE", card, token=on.token)[0] == 204
    assert asks(on, number, certificate=again["certificate"]) == ("Unknown", "ContractCancelled")


def test_strangers_with_a_contract(on: Setup) -> None:
    """Nobody here can check who signed it. If the station has done that, it is as before."""
    chain = add(on)["certificate"]
    everybody = {"name": "Nordlicht Laden", "accept_unknown_cards": True}
    assert on.api.call("PATCH", on.base, everybody, on.token)[0] in {200, 204}
    on.api.call("DELETE", f"{on.base}/plug-and-charge", token=on.token)
    assert asks(on, "DEABCC12345678", certificate=chain) == ("Invalid", "CertChainError")
    known: dict[str, Any] = {"iso15118CertificateHashData": hashes(chain)}
    assert asks(on, "DEABCC12345678", **known) == ("Accepted", None)


def test_the_number_on_a_card_is_no_contract(on: Setup) -> None:
    number = add(on)["card"]["number"]

    async def scenario() -> None:
        async with on.connect("ocpp1.6") as socket:
            answer = await Charger(socket).call("Authorize", {"idTag": number})
            assert answer["idTagInfo"]["status"] == "Invalid"
        async with on.connect("ocpp2.0.1") as socket:
            token = {"idToken": number, "type": "ISO14443"}
            answer = await Charger(socket).call("Authorize", {"idToken": token})
            assert answer["idTokenInfo"]["status"] == "Unknown"

    on.run(scenario)


def test_stations_get_the_root_of_the_contracts(on: Setup) -> None:
    station = Station()

    async def scenario() -> None:
        async with station.at(on):
            async with asyncio.timeout(5):
                while not station.chains:  # noqa: ASYNC110  # nothing tells us when
                    await asyncio.sleep(0.02)
            assert station.contract_roots == []
            assert "SetVariables" not in station.heard
            # The first contract, while the station is connected.
            made = await call(on, "POST", "/contracts", {"label": "Van 7"}, 201)
            async with asyncio.timeout(5):
                while not station.contract_roots:  # noqa: ASYNC110
                    await asyncio.sleep(0.02)
            await heard(station, "SetVariables")
        assert station.contract_roots == [made["root"]]
        assert len(station.roots) == 1
        # It may pass the contracts of cars on to us.
        [setting] = station.settings
        assert setting["component"]["name"] == "ISO15118Ctrlr"
        assert setting["variable"]["name"] == "CentralContractValidationAllowed"
        assert setting["attributeValue"] == "true"

    on.run(scenario)


def test_what_can_not_be_done_with_contracts(on: Setup) -> None:
    api, token, base = on.api, on.token, on.base
    card = add(on)["card"]
    shared = {"label": "Van 7", "at_partners": True}
    status, refused = api.call("PUT", f"{base}/cards/{card['id']}", shared, token)
    assert (status, refused["code"]) == (409, "contract_stays")
    plain = api.post(f"{base}/cards", 201, token, number="04B2", label="Plain")["id"]
    assert api.post(f"{base}/contracts/{plain}/renew", 409, token)["code"] == "not_a_contract"

    # The server got another SECRETS_KEY.
    vault, api._app.state.vault = api._app.state.vault, Fernet(Fernet.generate_key())
    refused = api.post(f"{base}/contracts", 409, token, label="Van 8")
    assert refused["code"] == "no_plug_and_charge"
    api._app.state.vault = vault

    # They go with the root.
    assert api.call("DELETE", f"{base}/plug-and-charge", token=token)[0] == 204
    cards = api.call("GET", f"{base}/cards", token=token)[1]
    assert sorted(one["number"] for one in cards) == ["04A1", "04B2"]
    refused = api.post(f"{base}/contracts", 409, token, label="Van 7")
    assert refused["code"] == "plug_and_charge_is_off"
