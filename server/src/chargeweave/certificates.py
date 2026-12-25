"""Certificates for Plug and Charge, as ISO 15118-2 wants them.

A car only trusts a charging station whose certificate leads up to a root that the car knows. This
makes such a root for an organisation, for cars and stations of its own. Public ones belong to
companies that sell certificates, and aren't used here.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from cryptography import x509
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

# The certificate of a station is good for so long. ISO 15118-2 wants it to be short, because cars
# can't look up whether it was revoked.
STATION_FOR = timedelta(days=90)
# Stations last for years, and to give all cars another root is a lot of work.
AUTHORITY_FOR = timedelta(days=20 * 365)
# How wrong a clock may be.
SLACK = timedelta(hours=1)
# What a name may be long in a certificate.
MOST_NAME = 64

type Certificate = x509.Certificate


@dataclass(frozen=True)
class Authority:
    """Signs certificates. The root has signed only this one, and its key is gone."""

    root: str
    certificate: str
    key: bytes


@dataclass(frozen=True)
class Issued:
    # The station's own certificate, then that of who signed it.
    chain: str
    serial: str
    until: datetime


class BadRequestError(Exception):
    """The station's request can't be signed."""


def new_authority(organisation: str, now: datetime) -> Authority:
    """A root for the stations of an organisation, and who signs in its name."""
    root_key, key = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    root_name = _name("V2G Root CA", organisation, "V2G")
    root = _authority(root_name, root_name, root_key, root_key, now, below=1)
    certificate = _authority(
        _name("CPO Sub-CA", organisation, "V2G"), root_name, key, root_key, now, below=0
    )
    return Authority(
        _pem(root),
        _pem(certificate),
        key.private_bytes(
            serialization.Encoding.DER,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )


def sign_station(
    request: str, authority: Authority, organisation: str, identity: str, now: datetime
) -> Issued:
    """The certificate that a station asks for, with the name it wants to have in it."""
    try:
        asked = x509.load_pem_x509_csr(request.encode())
        public = asked.public_key()
        if not isinstance(public, ec.EllipticCurvePublicKey) or not isinstance(
            public.curve, ec.SECP256R1
        ):
            raise BadRequestError("ISO 15118-2 wants a key on the curve P-256")
        if not asked.is_signature_valid:
            raise BadRequestError("it isn't signed with its key")
        names = asked.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    except (ValueError, UnsupportedAlgorithm, InvalidSignature) as error:
        raise BadRequestError("it can't be read") from error
    issuer = x509.load_pem_x509_certificate(authority.certificate.encode())
    key = serialization.load_der_private_key(authority.key, None)
    assert isinstance(key, ec.EllipticCurvePrivateKey)  # noqa: S101  # new_authority made it
    # It is the station's own name for its charger. That it is this station, its password says.
    name = str(names[0].value) if names and names[0].value else identity
    until = min(now + STATION_FOR, issuer.not_valid_after_utc).replace(microsecond=0)
    leaf = (
        _builder(_name(name, organisation, "CPO"), issuer.subject, public, now - SLACK, until)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(_usage(digital_signature=True, key_agreement=True), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    return Issued(_pem(leaf) + authority.certificate, _hex(leaf.serial_number), until)


def serial_of(certificate: str) -> str:
    return _hex(x509.load_pem_x509_certificate(certificate.encode()).serial_number)


def ends(certificate: str) -> datetime:
    return x509.load_pem_x509_certificate(certificate.encode()).not_valid_after_utc


def fingerprint(certificate: str) -> str:
    return x509.load_pem_x509_certificate(certificate.encode()).fingerprint(hashes.SHA256()).hex()


def _hex(serial: int) -> str:
    """Without zeros in front, as OCPP wants it."""
    return f"{serial:x}"


def _name(common: str, organisation: str, domain: str) -> x509.Name:
    # The organisation keeps the size down: some cars take 800 bytes at most.
    return x509.Name(
        [
            x509.NameAttribute(NameOID.COMMON_NAME, common[:MOST_NAME]),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, organisation[:MOST_NAME]),
            x509.NameAttribute(NameOID.DOMAIN_COMPONENT, domain),
        ]
    )


def _builder(
    subject: x509.Name,
    issuer: x509.Name,
    public: ec.EllipticCurvePublicKey,
    since: datetime,
    until: datetime,
) -> x509.CertificateBuilder:
    return (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(public)
        .serial_number(x509.random_serial_number())
        .not_valid_before(since)
        .not_valid_after(until)
    )


def _authority(
    subject: x509.Name,
    issuer: x509.Name,
    key: ec.EllipticCurvePrivateKey,
    signed_with: ec.EllipticCurvePrivateKey,
    now: datetime,
    *,
    below: int,
) -> Certificate:
    public = key.public_key()
    return (
        _builder(subject, issuer, public, now - SLACK, now + AUTHORITY_FOR)
        .add_extension(x509.BasicConstraints(ca=True, path_length=below), critical=True)
        .add_extension(_usage(key_cert_sign=True, crl_sign=True), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(signed_with.public_key()),
            critical=False,
        )
        .sign(signed_with, hashes.SHA256())
    )


def _usage(**wanted: bool) -> x509.KeyUsage:
    names = (
        "digital_signature",
        "content_commitment",
        "key_encipherment",
        "data_encipherment",
        "key_agreement",
        "key_cert_sign",
        "crl_sign",
        "encipher_only",
        "decipher_only",
    )
    return x509.KeyUsage(**{name: wanted.get(name, False) for name in names})


def _pem(certificate: Certificate) -> str:
    return certificate.public_bytes(serialization.Encoding.PEM).decode()
