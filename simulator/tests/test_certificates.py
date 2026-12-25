"""What a station keeps for Plug and Charge."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from chargeweave_simulator.certificates import Certificates
from chargeweave_simulator.station import Station, Talk
from chargeweave_simulator.v21 import Talk21
from chargeweave_simulator.v201 import Talk201
from tests.server import Server
from tests.test_station import play

# What the server says that the time is.
NOW = datetime(2027, 1, 1, 10, tzinfo=UTC)


class Signer:
    """Signs in the name of a root of its own."""

    def __init__(self, name: str = "Root") -> None:
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
        self.root = self._sign(self.name, self.key.public_key(), NOW + timedelta(days=99))

    def sign(self, request: str, until: datetime = NOW + timedelta(days=9)) -> str:
        asked = x509.load_pem_x509_csr(request.encode())
        assert asked.is_signature_valid
        key = asked.public_key()
        assert isinstance(key, ec.EllipticCurvePublicKey)
        return self._sign(asked.subject, key, until)

    def _sign(self, subject: x509.Name, key: ec.EllipticCurvePublicKey, until: datetime) -> str:
        made = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(self.name)
            .public_key(key)
            .serial_number(x509.random_serial_number())
            .not_valid_before(NOW - timedelta(days=1))
            .not_valid_after(until)
            .sign(self.key, hashes.SHA256())
        )
        return made.public_bytes(serialization.Encoding.PEM).decode()


def serial(pem: str) -> str:
    return f"{x509.load_pem_x509_certificate(pem.encode()).serial_number:x}"


def test_which_certificates_a_station_takes() -> None:
    signer, other, mine = Signer(), Signer("Other"), Certificates()
    assert not mine.take(signer.sign(mine.request("CW-1")), NOW), "it has no root yet"
    assert not mine.add_root("nonsense")
    assert not mine.add_root(signer.sign(mine.request("CW-1"))), "it didn't sign itself"
    assert mine.add_root(signer.root)
    assert mine.add_root(signer.root)
    assert len(mine.roots) == 1

    old = signer.sign(mine.request("CW-1"))
    asked = mine.request("CW-1")
    for bad in ("nonsense", old, other.sign(asked), signer.sign(asked, NOW)):
        assert not mine.take(bad, NOW)
    assert mine.names_of_chain() == []
    good = signer.sign(asked)
    assert mine.take(good, NOW)
    assert [name.serial for name in mine.names_of_chain()] == [serial(good)]
    assert not mine.take(good, NOW), "it hasn't asked for another"


@pytest.mark.parametrize("version", [Talk201, Talk21])
def test_a_station_gets_a_certificate(version: type[Talk]) -> None:
    signer = Signer()

    async def scenario(server: Server, station: Station) -> None:
        server.answers["SignCertificate"] = [{"status": "Accepted"}]

        async def there() -> Any:
            kinds = ["V2GRootCertificate", "V2GCertificateChain"]
            return await server.tell("GetInstalledCertificateIds", certificateType=kinds)

        async def sign(kind: str = "V2GCertificate") -> Any:
            told = await server.tell("TriggerMessage", requestedMessage="SignV2GCertificate")
            assert told["status"] == "Accepted"
            asked = await server.heard("SignCertificate")
            assert asked["certificateType"] == "V2GCertificate"
            chain = signer.sign(asked["csr"])
            answer = await server.tell(
                "CertificateSigned", certificateChain=chain, certificateType=kind
            )
            return answer["status"], chain

        assert await there() == {"status": "NotFound"}
        for kind, says in (("CSMSRootCertificate", "Rejected"), ("V2GRootCertificate", "Accepted")):
            answer = await server.tell(
                "InstallCertificate", certificateType=kind, certificate=signer.root
            )
            assert answer["status"] == says
        assert (await sign("ChargingStationCertificate"))[0] == "Rejected"
        status, chain = await sign()
        assert status == "Accepted"
        found = (await there())["certificateHashDataChain"]
        assert {
            one["certificateType"]: one["certificateHashData"]["serialNumber"] for one in found
        } == {"V2GRootCertificate": serial(signer.root), "V2GCertificateChain": serial(chain)}
        # The root and what it has signed have the same issuer.
        first, second = (one["certificateHashData"] for one in found)
        assert first["issuerNameHash"] == second["issuerNameHash"]
        assert first["issuerKeyHash"] == second["issuerKeyHash"]
        assert station.certificates.chain

        other = await server.tell("TriggerMessage", requestedMessage="Heartbeat")
        assert other["status"] == "NotImplemented"

    play(version, scenario)
