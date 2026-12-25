"""A SAML provider that isn't on the internet, for the tests."""

import base64
import http.client
import zlib
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from lxml import etree
from signxml import methods
from signxml.algorithms import DigestAlgorithm, SignatureMethod
from signxml.signer import XMLSigner

from .identity_provider import OTHER_RSA, RSA

HERE = "http://web.test/sso/saml"
SAML = "urn:oasis:names:tc:SAML:2.0:"


def certificate(key: rsa.RSAPrivateKey, days: int = 30) -> x509.Certificate:
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "login.example")])
    now = datetime.now(UTC)
    return (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=60))
        .not_valid_after(now + timedelta(days=days))
        .sign(key, hashes.SHA256())
    )


OWN, OTHER, OLD = certificate(RSA), certificate(OTHER_RSA), certificate(RSA, days=-1)


def at(seconds: int) -> str:
    return (datetime.now(UTC) + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class SamlProvider:
    metadata_url = "https://login.example/metadata"

    def __init__(self) -> None:
        self.entity_id = "https://login.example/saml"
        self.sign_on_url = "https://login.example/saml/sign-on?tenant=1"
        self.certificates = [OWN]
        self.key = RSA
        self.method = SignatureMethod.RSA_SHA256
        self.digest = DigestAlgorithm.SHA256
        self.signed = "Assertion"
        self.down = False
        # What the tests change to make it wrong: texts in the answer before it is signed, the
        # answer after that, and texts in the metadata.
        self.before: dict[str, str] = {}
        self.after: Callable[[Any], None] = lambda root: None
        self.in_metadata: dict[str, str] = {}
        # In seconds from now.
        self.begins, self.ends, self.confirmed_until = -5, 300, 300
        self.name_id = "person-1"
        self.name_id_format = f"{SAML}nameid-format:persistent"
        self.attributes: dict[str, str] = {
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress": "",
            "urn:oid:2.5.4.42": "Lena",
            "urn:oid:2.5.4.4": "Brandt",
        }

    def metadata(self) -> str:
        keys = "".join(
            f"""<md:KeyDescriptor use="signing"><ds:KeyInfo><ds:X509Data><ds:X509Certificate>
            {base64.encodebytes(one.public_bytes(serialization.Encoding.DER)).decode()}
            </ds:X509Certificate></ds:X509Data></ds:KeyInfo></md:KeyDescriptor>"""
            for one in self.certificates
        )
        text = f"""<?xml version="1.0" encoding="UTF-8"?>
        <md:EntityDescriptor xmlns:md="{SAML}metadata" xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
            entityID="{self.entity_id}">
          <md:IDPSSODescriptor protocolSupportEnumeration="{SAML}protocol">{keys}
            <md:SingleSignOnService Binding="{SAML}bindings:HTTP-POST"
              Location="https://login.example/other"/>
            <md:SingleSignOnService Binding="{SAML}bindings:HTTP-Redirect"
              Location="{self.sign_on_url}"/>
          </md:IDPSSODescriptor>
        </md:EntityDescriptor>"""
        return _replaced(text, self.in_metadata)

    async def request(
        self,
        method: str,
        url: str,
        content: bytes | None,
        headers: Mapping[str, str],
        *,
        private: bool = False,
    ) -> tuple[int, bytes]:
        """Stands in for internet.request."""
        if self.down:
            raise http.client.RemoteDisconnected("no answer")
        if (method, url) == ("GET", self.metadata_url):
            return 200, self.metadata().encode()
        return 404, b""

    def visit(self, url: str, email: str) -> dict[str, str]:
        """What a browser does there. Gives the form that it sends back."""
        assert url.startswith(f"{self.sign_on_url}&")
        query = {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}
        assert len(query["RelayState"].encode()) <= 80  # more isn't allowed
        asked = etree.fromstring(zlib.decompress(base64.b64decode(query["SAMLRequest"]), -15))
        assert asked.tag == f"{{{SAML}protocol}}AuthnRequest"
        assert asked.get("AssertionConsumerServiceURL") == HERE
        assert asked.get("Destination") == self.sign_on_url
        assert asked.findtext(f"{{{SAML}assertion}}Issuer") == HERE
        answer = self.answer(str(asked.get("ID")), email)
        return {
            "relay_state": query["RelayState"],
            "saml_response": base64.b64encode(answer).decode(),
        }

    def answer(self, request_id: str, email: str) -> bytes:
        attributes = "".join(
            f'<saml:Attribute Name="{name}"><saml:AttributeValue>{value or email}'
            "</saml:AttributeValue></saml:Attribute>"
            for name, value in self.attributes.items()
        )
        text = f"""<samlp:Response xmlns:samlp="{SAML}protocol" xmlns:saml="{SAML}assertion"
            ID="_response" Version="2.0" IssueInstant="{at(0)}" Destination="{HERE}"
            InResponseTo="{request_id}">
          <saml:Issuer>{self.entity_id}</saml:Issuer>
          <samlp:Status><samlp:StatusCode Value="{SAML}status:Success"/></samlp:Status>
          <saml:Assertion ID="_assertion" Version="2.0" IssueInstant="{at(0)}">
            <saml:Issuer>{self.entity_id}</saml:Issuer>
            <saml:Subject>
              <saml:NameID Format="{self.name_id_format}">{self.name_id}</saml:NameID>
              <saml:SubjectConfirmation Method="{SAML}cm:bearer">
                <saml:SubjectConfirmationData InResponseTo="{request_id}" Recipient="{HERE}"
                  NotOnOrAfter="{at(self.confirmed_until)}"/>
              </saml:SubjectConfirmation>
            </saml:Subject>
            <saml:Conditions NotBefore="{at(self.begins)}" NotOnOrAfter="{at(self.ends)}">
              <saml:AudienceRestriction><saml:Audience>{HERE}</saml:Audience>
              </saml:AudienceRestriction>
            </saml:Conditions>
            <saml:AuthnStatement AuthnInstant="{at(0)}"/>
            <saml:AttributeStatement>{attributes}</saml:AttributeStatement>
          </saml:Assertion>
        </samlp:Response>"""
        root = etree.fromstring(_replaced(text, self.before))
        if self.signed == "Response":
            root = self._sign(root)
        elif self.signed == "Assertion":
            assertion = root.find(f"{{{SAML}assertion}}Assertion")
            assert assertion is not None
            root.replace(assertion, self._sign(assertion))
        self.after(root)
        return etree.tostring(root)

    def _sign(self, element: Any) -> Any:
        # Some tests sign with what nobody should.
        with mock.patch("signxml.signer._check_signing_algorithms"):
            signer = XMLSigner(methods.enveloped, self.method, self.digest)
            return signer.sign(
                element,
                key=self.key,
                cert=[OWN],
                reference_uri=element.get("ID"),
                id_attribute="ID",
            )


def _replaced(text: str, changes: dict[str, str]) -> str:
    for old, new in changes.items():
        assert old in text, old
        text = text.replace(old, new)
    return text
