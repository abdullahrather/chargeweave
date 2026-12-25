"""What a station keeps for Plug and Charge, so that cars can trust it.

These are roots that the server gives it, and a certificate of its own. The key never leaves it.
"""

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from itertools import pairwise

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


@dataclass(frozen=True)
class Name:
    """What OCPP calls a certificate by. The first two are hashes about who signed it."""

    issuer: str
    issuer_key: str
    serial: str


@dataclass
class Certificates:
    roots: list[x509.Certificate] = field(default_factory=list)
    # Its own, then those that lead up to a root.
    chain: list[x509.Certificate] = field(default_factory=list)
    # The key it has asked for a certificate with.
    _new_key: ec.EllipticCurvePrivateKey | None = None

    def add_root(self, pem: str) -> bool:
        try:
            root = x509.load_pem_x509_certificate(pem.encode())
            root.verify_directly_issued_by(root)
        except ValueError, TypeError, InvalidSignature:
            return False
        if root not in self.roots:
            self.roots.append(root)
        return True

    def request(self, name: str) -> str:
        """Asks for a certificate, with a new key."""
        self._new_key = ec.generate_private_key(ec.SECP256R1())
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name[:64])])
        made = x509.CertificateSigningRequestBuilder().subject_name(subject)
        signed = made.sign(self._new_key, hashes.SHA256())
        return signed.public_bytes(serialization.Encoding.PEM).decode()

    def take(self, pem: str, now: datetime) -> bool:
        """Only one for the key that it has asked with, and that leads up to a root it has."""
        try:
            chain = x509.load_pem_x509_certificates(pem.encode())
            if self._new_key is None or chain[0].public_key() != self._new_key.public_key():
                return False
            for one, by in pairwise(chain):
                one.verify_directly_issued_by(by)
            if not any(_is_from(chain[-1], root) for root in self.roots):
                return False
        except ValueError, TypeError, InvalidSignature:
            return False
        if not all(one.not_valid_before_utc <= now < one.not_valid_after_utc for one in chain):
            return False
        self.chain, self._new_key = chain, None
        return True

    def names_of_roots(self) -> list[Name]:
        return [_name(root, root) for root in self.roots]

    def names_of_chain(self) -> list[Name]:
        """Its own, then those above it. Empty without one."""
        above = [*self.chain[1:], *(root for root in self.roots if self._ends_at(root))]
        return [_name(one, by) for one, by in zip(self.chain, above, strict=False)]

    def _ends_at(self, root: x509.Certificate) -> bool:
        return bool(self.chain) and _is_from(self.chain[-1], root)


def _is_from(certificate: x509.Certificate, root: x509.Certificate) -> bool:
    try:
        certificate.verify_directly_issued_by(root)
    except ValueError, TypeError, InvalidSignature:
        return False
    return True


def _name(certificate: x509.Certificate, by: x509.Certificate) -> Name:
    # Only the key itself, without what says which kind it is.
    key = by.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return Name(
        hashlib.sha256(certificate.issuer.public_bytes()).hexdigest(),
        hashlib.sha256(key).hexdigest(),
        f"{certificate.serial_number:x}",
    )
