"""Certificates for Plug and Charge: how stations get them, and what the page shows."""

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from pydantic import SecretStr
from sqlalchemy import text

from .test_certificates import request
from .test_configuration import call
from .test_gateway import BOOT_16, BOOT_201, Charger, Setup, setup

__all__ = ["setup"]

PATH = "/plug-and-charge"


@pytest.fixture
def ready(setup: Setup) -> Setup:
    """The gateway can read what the API has encrypted."""
    key = Fernet.generate_key()
    setup.api._app.state.vault = Fernet(key)
    setup.settings.secrets_key = SecretStr(key.decode())
    return setup


def serial(certificate: str) -> str:
    return f"{x509.load_pem_x509_certificate(certificate.encode()).serial_number:X}"


class Station:
    """A station with a place for certificates."""

    def __init__(self) -> None:
        self.roots: list[str] = []
        self.contract_roots: list[str] = []
        self.chains: list[str] = []
        self.heard: list[str] = []
        self.settings: list[dict[str, Any]] = []
        # What it says instead of Accepted.
        self.says: dict[str, str] = {}
        self.request = request()
        self.kind: str | None = "V2GCertificate"
        # It breaks down when it gets its certificate, but keeps it.
        self.breaks = False
        self.answers: list[str] = []

    @contextlib.asynccontextmanager
    async def at(self, setup: Setup, version: str = "ocpp2.0.1") -> AsyncIterator[None]:
        async with setup.connect(version) as socket:
            await Charger(socket).call(
                "BootNotification", BOOT_16 if version == "ocpp1.6" else BOOT_201
            )
            async with asyncio.TaskGroup() as tasks:
                listening = tasks.create_task(self._listen(socket))
                yield
                listening.cancel()

    async def _listen(self, socket: Any) -> None:
        async for raw in socket:
            kind, unique_id, *rest = json.loads(raw)
            if kind == 3:
                self.answers.append(rest[0]["status"])
                continue
            action, payload = rest
            self.heard.append(action)
            known = getattr(self, action, None)
            if known is None:
                await socket.send(json.dumps([4, unique_id, "NotImplemented", "", {}]))
                continue
            says = self.says.get(action, "Accepted")
            try:
                answer = known(payload) if says == "Accepted" else {"status": says}
            except ConnectionResetError:
                await socket.close()
                return
            await socket.send(json.dumps([3, unique_id, answer]))
            if action == "TriggerMessage" and says == "Accepted":
                asks = {"csr": self.request}
                if self.kind:
                    asks["certificateType"] = self.kind
                await socket.send(json.dumps([2, "csr", "SignCertificate", asks]))

    def GetInstalledCertificateIds(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert set(payload["certificateType"]) == {
            "V2GRootCertificate",
            "MORootCertificate",
            "V2GCertificateChain",
        }
        there = [("V2GRootCertificate", one) for one in self.roots]
        there += [("MORootCertificate", one) for one in self.contract_roots]
        there += [("V2GCertificateChain", one) for one in self.chains]
        if not there:
            return {"status": "NotFound"}
        return {
            "status": "Accepted",
            "certificateHashDataChain": [
                {
                    "certificateType": kind,
                    "certificateHashData": {
                        "hashAlgorithm": "SHA256",
                        "issuerNameHash": "00",
                        "issuerKeyHash": "00",
                        # Some write zeros in front.
                        "serialNumber": serial(one).zfill(40),
                    },
                }
                for kind, one in there
            ],
        }

    def InstallCertificate(self, payload: dict[str, Any]) -> dict[str, Any]:
        kinds = {
            "V2GRootCertificate": self.roots,
            "MORootCertificate": self.contract_roots,
        }
        kinds[payload["certificateType"]].append(payload["certificate"])
        return {"status": "Accepted"}

    def SetVariables(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.settings += payload["setVariableData"]
        return {
            "setVariableResult": [
                {
                    "attributeStatus": "Accepted",
                    "component": one["component"],
                    "variable": one["variable"],
                }
                for one in payload["setVariableData"]
            ]
        }

    def TriggerMessage(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert payload["requestedMessage"] == "SignV2GCertificate"
        return {"status": "Accepted"}

    def CertificateSigned(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert payload["certificateType"] == "V2GCertificate"
        self.chains = [payload["certificateChain"]]
        if self.breaks:
            raise ConnectionResetError
        return {"status": "Accepted"}


async def shown(setup: Setup, until: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
    """What the page says about the station, once it is so."""
    async with asyncio.timeout(5):
        while True:
            found = (await call(setup, "GET", PATH))["stations"]
            if found and until(found[0]):
                return dict(found[0])
            await asyncio.sleep(0.02)


async def heard(station: Station, action: str, times: int = 1) -> None:
    async with asyncio.timeout(5):
        while station.heard.count(action) < times:  # noqa: ASYNC110  # nothing tells us when
            await asyncio.sleep(0.02)


@pytest.mark.parametrize("version", ["ocpp2.0.1", "ocpp2.1"])
def test_a_station_gets_the_root_and_a_certificate(ready: Setup, version: str) -> None:
    station = Station()

    async def scenario() -> None:
        async with station.at(ready, version):
            # It is there already when somebody turns it on.
            root = (await call(ready, "POST", PATH, want=201))["pem"]
            found = await shown(ready, lambda one: one["until"])
            assert (found["station"], found["has_root"], found["refused"]) == ("One", True, None)
            assert station.roots == [root]
            leaf, above = x509.load_pem_x509_certificates(station.chains[0].encode())
            leaf.verify_directly_issued_by(above)
            above.verify_directly_issued_by(x509.load_pem_x509_certificate(root.encode()))
            asked = x509.load_pem_x509_csr(station.request.encode())
            assert leaf.public_key() == asked.public_key()
            assert station.answers == ["Accepted"]

        # It has all it needs now.
        station.heard.clear()
        async with station.at(ready, version):
            await heard(station, "GetInstalledCertificateIds")
            await asyncio.sleep(0.2)
            assert (await shown(ready, bool))["refused"] is None
        assert not {"InstallCertificate", "TriggerMessage"} & set(station.heard)

    ready.run(scenario)


def test_a_new_one_comes_before_the_old_one_ends(ready: Setup) -> None:
    station = Station()

    async def scenario() -> None:
        await call(ready, "POST", PATH, want=201)
        async with station.at(ready):
            await shown(ready, lambda one: one["until"])
        first = station.chains[0]
        with ready.owner.begin() as db:
            db.execute(
                text(
                    "UPDATE station_certificates SET until = now() + interval '29 days',"
                    " issued_at = now() - interval '61 days'"
                )
            )
        async with station.at(ready):
            await heard(station, "CertificateSigned", 2)
        assert station.chains[0] != first
        assert len(station.roots) == 1

        # One that is lost is only made again after a while.
        station.chains.clear()
        station.heard.clear()
        async with station.at(ready):
            await heard(station, "GetInstalledCertificateIds")
            await asyncio.sleep(0.2)
        assert "TriggerMessage" not in station.heard

    ready.run(scenario)


def test_a_station_that_breaks_down_while_it_takes_its_certificate(ready: Setup) -> None:
    """As EVerest 2025.10 does with its first one."""
    station = Station()
    station.breaks = True

    async def scenario() -> None:
        await call(ready, "POST", PATH, want=201)
        async with station.at(ready):
            await heard(station, "CertificateSigned")
        async with station.at(ready):
            assert (await shown(ready, lambda one: one["until"]))["refused"] is None
        assert station.heard.count("TriggerMessage") == 1

    ready.run(scenario)


@pytest.mark.parametrize(
    ("action", "refused"),
    [
        ("InstallCertificate", "root"),
        ("TriggerMessage", "request"),
        ("CertificateSigned", "certificate"),
    ],
)
def test_what_a_station_refuses_is_shown(ready: Setup, action: str, refused: str) -> None:
    station = Station()
    station.says[action] = "Rejected"

    async def scenario() -> None:
        await call(ready, "POST", PATH, want=201)
        async with station.at(ready):
            found = await shown(ready, lambda one: one["refused"])
        assert (found["refused"], found["answer"]) == (refused, "Rejected")
        assert found["until"] is None

    ready.run(scenario)


def test_a_station_that_does_not_know_certificates(
    ready: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delattr(Station, "GetInstalledCertificateIds")

    async def scenario() -> None:
        await call(ready, "POST", PATH, want=201)
        async with Station().at(ready):
            found = await shown(ready, lambda one: one["refused"])
        assert (found["refused"], found["answer"]) == ("look", "NotImplemented")

    ready.run(scenario)


def test_a_request_that_can_not_be_signed(ready: Setup) -> None:
    station = Station()
    station.request = "nonsense"

    async def scenario() -> None:
        await call(ready, "POST", PATH, want=201)
        async with station.at(ready):
            found = await shown(ready, lambda one: one["refused"])
        assert (found["refused"], found["answer"]) == ("certificate", "it can't be read")
        assert "CertificateSigned" not in station.heard

    ready.run(scenario)


@pytest.mark.parametrize("kind", [None, "ChargingStationCertificate"])
def test_only_certificates_for_cars_are_signed(ready: Setup, kind: str | None) -> None:
    station = Station()
    station.kind = kind

    async def scenario() -> None:
        await call(ready, "POST", PATH, want=201)
        async with station.at(ready):
            async with asyncio.timeout(5):
                while not station.answers:  # noqa: ASYNC110  # nothing tells us when
                    await asyncio.sleep(0.02)
        assert station.answers == ["Rejected"]
        assert "CertificateSigned" not in station.heard

    ready.run(scenario)


def test_nothing_is_signed_while_it_is_off(ready: Setup) -> None:
    asks = {"csr": request(), "certificateType": "V2GCertificate"}

    async def scenario() -> None:
        async with ready.connect("ocpp2.0.1") as socket:
            answer = await Charger(socket).call("SignCertificate", asks)
            assert answer["status"] == "Rejected"

    ready.run(scenario)


def test_a_station_with_1_6_is_not_asked(ready: Setup) -> None:
    async def scenario() -> None:
        await call(ready, "POST", PATH, want=201)
        station = Station()
        async with station.at(ready, "ocpp1.6"):
            await asyncio.sleep(0.2)
        assert "GetInstalledCertificateIds" not in station.heard
        assert (await call(ready, "GET", PATH))["stations"] == []

    ready.run(scenario)


def test_turning_it_on_and_off(ready: Setup) -> None:
    api, token, url = ready.api, ready.token, ready.base + PATH
    assert api.call("GET", url, token=token)[1] == {"root": None, "stations": []}
    root = api.post(url, 201, token)
    assert api.call("GET", url, token=token)[1]["root"] == root
    assert api.post(url, 409, token)["code"] == "plug_and_charge_is_on"
    pem = x509.load_pem_x509_certificate(root["pem"].encode())
    assert "Nordlicht Laden" in pem.subject.rfc4514_string()

    with ready.owner.connect() as db:
        key = db.scalar(text("SELECT key FROM authorities"))
    with pytest.raises(ValueError, match="deserialize"):
        serialization.load_der_private_key(key, None)
    serialization.load_der_private_key(api._app.state.vault.decrypt(key), None)

    for _ in range(2):
        assert api.call("DELETE", url, token=token)[0] == 204
    assert api.call("GET", url, token=token)[1]["root"] is None
    # Another root, for good.
    assert api.post(url, 201, token)["fingerprint"] != root["fingerprint"]
    log = api.call("GET", f"{ready.base}/audit-log?limit=3", token=token)[1]
    assert [entry["action"].split(".")[1] for entry in log] == [
        "turned_on",
        "turned_off",
        "turned_on",
    ]

    api.call("DELETE", url, token=token)
    api._app.state.vault = None
    assert api.post(url, 409, token)["code"] == "no_plug_and_charge"
