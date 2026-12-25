"""Certificates for Plug and Charge, checked with OpenSSL, which knows nothing of this code."""

import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID

from chargeweave.certificates import BadRequestError, new_authority, sign_station

NOW = datetime.now(UTC)
NAME = "Nordlicht Laden GmbH & Co. KG, Häfen"


def request(
    key: ec.EllipticCurvePrivateKey | rsa.RSAPrivateKey | None = None, name: str = "DE*NLL*E1"
) -> str:
    subject = [x509.NameAttribute(NameOID.COMMON_NAME, name)] if name else []
    made = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(x509.Name(subject))
        .sign(key or ec.generate_private_key(ec.SECP256R1()), hashes.SHA256())
    )
    return made.public_bytes(serialization.Encoding.PEM).decode()


def openssl(*arguments: str | Path) -> str:
    return subprocess.run(  # noqa: S603
        ["openssl", *arguments],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def test_a_chain_that_openssl_accepts(tmp_path: Path) -> None:
    authority = new_authority(NAME, NOW)
    issued = sign_station(request(), authority, NAME, "CW-1", NOW)
    root, sub, leaf = (tmp_path / name for name in ("root.pem", "sub.pem", "leaf.pem"))
    root.write_text(authority.root)
    sub.write_text(authority.certificate)
    leaf.write_text(issued.chain)
    checked = openssl("verify", "-x509_strict", "-CAfile", root, "-untrusted", sub, leaf)
    assert checked.strip().endswith("OK")
    assert issued.chain.endswith(authority.certificate)

    shown = openssl("x509", "-in", leaf, "-noout", "-subject", "-serial", "-ext", "keyUsage")
    assert "DE*NLL*E1" in shown
    assert "CPO" in shown
    assert "Digital Signature, Key Agreement" in shown
    assert f"serial={issued.serial.upper()}" in shown.replace("serial=0", "serial=")
    assert timedelta(days=89) < issued.until - NOW <= timedelta(days=90)
    # Some cars have no room for more.
    one = x509.load_pem_x509_certificate(leaf.read_bytes())
    assert len(one.public_bytes(serialization.Encoding.DER)) <= 800


def test_a_station_without_a_name_gets_its_identity() -> None:
    authority = new_authority("Depot", NOW)
    chain = sign_station(request(name=""), authority, "Depot", "CW-1", NOW).chain
    subject = x509.load_pem_x509_certificate(chain.encode()).subject
    assert subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value == "CW-1"


def test_what_is_not_signed() -> None:
    authority = new_authority("Depot", NOW)
    good = request()
    other = x509.load_pem_x509_csr(request().encode()).public_bytes(serialization.Encoding.DER)
    forged = bytearray(other)
    forged[-1] ^= 1
    broken = x509.load_der_x509_csr(bytes(forged)).public_bytes(serialization.Encoding.PEM)
    for bad in (
        "",
        "nonsense",
        good[:200],
        broken.decode(),
        request(ec.generate_private_key(ec.SECP384R1())),
        request(rsa.generate_private_key(65537, 2048)),
    ):
        with pytest.raises(BadRequestError):
            sign_station(bad, authority, "Depot", "CW-1", NOW)
