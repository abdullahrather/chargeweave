"""SAML 2.0, as the program that people are signed in to.

The specification is https://docs.oasis-open.org/security/saml/v2.0/. We only take answers to what
we asked, sent through the browser as a form (the "Web Browser SSO Profile"). Nothing in an answer
counts but what the provider's own key has signed: signxml gives back that part, and only that part
is read, so whatever else was put around it is never seen.
"""

import base64
import http.client
import secrets
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode, urlsplit

from cryptography import x509
from lxml import etree
from signxml.algorithms import DigestAlgorithm, SignatureMethod
from signxml.verifier import SignatureConfiguration, XMLVerifier

from chargeweave.internet import NotAsked, TooLong, request
from chargeweave.oidc import LEEWAY, NotProven, Unreachable

type _Element = etree._Element

_ASSERTION = "{urn:oasis:names:tc:SAML:2.0:assertion}"
_PROTOCOL = "{urn:oasis:names:tc:SAML:2.0:protocol}"
_METADATA = "{urn:oasis:names:tc:SAML:2.0:metadata}"
_SIGNATURE = "{http://www.w3.org/2000/09/xmldsig#}"
_REDIRECT = "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
_POST = "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
_SUCCESS = "urn:oasis:names:tc:SAML:2.0:status:Success"
_BEARER = "urn:oasis:names:tc:SAML:2.0:cm:bearer"
_TRANSIENT = "urn:oasis:names:tc:SAML:2.0:nameid-format:transient"

# Neither SHA-1 nor those where whoever can check a signature can also make one.
_METHODS = frozenset(
    one for one in SignatureMethod if "SHA1" not in one.name and "HMAC" not in one.name
)
_DIGESTS = frozenset(one for one in DigestAlgorithm if one.name != "SHA1")

# What providers call things, in small letters. The numbers are those of LDAP.
_CLAIMS = "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/"
_EMAIL = (
    "email",
    "mail",
    "emailaddress",
    f"{_CLAIMS}emailaddress",
    "urn:oid:0.9.2342.19200300.100.1.3",
    "urn:oid:1.2.840.113549.1.9.1",
)
_NAME = (
    "displayname",
    "http://schemas.microsoft.com/identity/claims/displayname",
    "urn:oid:2.16.840.1.113730.3.1.241",
)
_FIRST_NAME = ("firstname", "givenname", f"{_CLAIMS}givenname", "urn:oid:2.5.4.42")
_LAST_NAME = ("lastname", "surname", "sn", f"{_CLAIMS}surname", "urn:oid:2.5.4.4")


def new_request_id() -> str:
    return f"_{secrets.token_hex(20)}"  # it may not begin with a digit


@dataclass(frozen=True)
class Provider:
    entity_id: str
    sign_on_url: str
    certificates: tuple[x509.Certificate, ...]

    def address(self, here: str, request_id: str, state: str) -> str:
        """Where the browser goes to sign in. `here` is what we are called, and the way back."""
        asked = etree.Element(
            f"{_PROTOCOL}AuthnRequest",
            {
                "ID": request_id,
                "Version": "2.0",
                "IssueInstant": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "Destination": self.sign_on_url,
                "ProtocolBinding": _POST,
                "AssertionConsumerServiceURL": here,
            },
            nsmap={"samlp": _PROTOCOL[1:-1], "saml": _ASSERTION[1:-1]},
        )
        etree.SubElement(asked, f"{_ASSERTION}Issuer").text = here
        etree.SubElement(asked, f"{_PROTOCOL}NameIDPolicy", {"AllowCreate": "true"})
        small = zlib.compressobj(wbits=-zlib.MAX_WBITS)
        content = small.compress(etree.tostring(asked)) + small.flush()
        query = urlencode({"SAMLRequest": base64.b64encode(content).decode(), "RelayState": state})
        joint = "&" if urlsplit(self.sign_on_url).query else "?"
        return f"{self.sign_on_url}{joint}{query}"

    def who(self, here: str, request_id: str, answer: str) -> dict[str, Any]:
        """What the provider says about the person, once it is certain that it is meant for us.
        Called as in OpenID Connect."""
        try:
            root = _parse(base64.b64decode(answer))
        except ValueError as error:
            raise NotProven(f"no SAML: {error}") from error
        if root.tag != f"{_PROTOCOL}Response":
            raise NotProven("no SAML response")
        status = root.find(f"{_PROTOCOL}Status/{_PROTOCOL}StatusCode")
        if status is None or status.get("Value") != _SUCCESS:
            raise NotProven("the provider says that it didn't work")
        assertion = self._signed_assertion(root)
        self._check_conditions(assertion, here)
        subject = _only(assertion, f"{_ASSERTION}Subject")
        if not any(
            _is_for(one, here, request_id)
            for one in subject.iterfind(f"{_ASSERTION}SubjectConfirmation")
        ):
            raise NotProven("the assertion isn't an answer to this sign-in")
        return _claims(assertion, _only(subject, f"{_ASSERTION}NameID"))

    def _signed_assertion(self, root: _Element) -> _Element:
        """Either the whole response is signed, or the assertion in it."""
        if root.find(f"{_ASSERTION}EncryptedAssertion") is not None:
            raise NotProven("the assertion is encrypted")
        if root.find(f"{_SIGNATURE}Signature") is not None:
            signed = self._signed(root, root, "./")
            if signed.tag != root.tag:
                raise NotProven("something else than the response is signed")
            return _only(signed, f"{_ASSERTION}Assertion")
        inner = _only(root, f"{_ASSERTION}Assertion")
        signed = self._signed(root, inner, f"./{_ASSERTION}Assertion/")
        if signed.tag != inner.tag:
            raise NotProven("something else than the assertion is signed")
        return signed

    def _signed(self, root: _Element, holder: _Element, location: str) -> _Element:
        _only(holder, f"{_SIGNATURE}Signature")
        config = SignatureConfiguration(
            location=location, signature_methods=_METHODS, digest_algorithms=_DIGESTS
        )
        problem: Exception | None = None
        # There are two while the provider changes from one to the next.
        for certificate in self.certificates:
            try:
                found = XMLVerifier().verify(
                    root, x509_cert=certificate, id_attribute="ID", expect_config=config
                )
            except Exception as error:  # whatever is wrong with it, it proves nothing
                problem = error
                continue
            if not isinstance(found, list) and found.signed_xml is not None:
                return found.signed_xml
        raise NotProven(f"the signature isn't good: {problem!r}")

    def _check_conditions(self, assertion: _Element, here: str) -> None:
        if _text(_only(assertion, f"{_ASSERTION}Issuer")) != self.entity_id:
            raise NotProven("the assertion is from another provider")
        conditions = _only(assertion, f"{_ASSERTION}Conditions")
        if not _is_time(conditions):
            raise NotProven("the assertion isn't good at this time")
        audiences = conditions.findall(f"{_ASSERTION}AudienceRestriction")
        if not audiences or not all(
            here in [_text(one) for one in audience.iterfind(f"{_ASSERTION}Audience")]
            for audience in audiences
        ):
            raise NotProven("the assertion was made for another program")
        # We use each one once anyway, and hand none on.
        known = {f"{_ASSERTION}{name}" for name in ("OneTimeUse", "ProxyRestriction")}
        if any(one.tag not in known for one in conditions if one not in audiences):
            raise NotProven("the assertion has a condition that we don't know")
        if assertion.find(f"{_ASSERTION}AuthnStatement") is None:
            raise NotProven("the assertion doesn't say that anybody signed in")


def _is_for(confirmation: _Element, here: str, request_id: str) -> bool:
    data = confirmation.find(f"{_ASSERTION}SubjectConfirmationData")
    return (
        confirmation.get("Method") == _BEARER
        and data is not None
        and data.get("Recipient") == here
        and data.get("InResponseTo") == request_id
        and data.get("NotOnOrAfter") is not None
        and _is_time(data)
    )


def _is_time(element: _Element) -> bool:
    now, leeway = datetime.now(UTC), timedelta(seconds=LEEWAY)
    begin, end = _time(element.get("NotBefore")), _time(element.get("NotOnOrAfter"))
    return (begin is None or begin - leeway <= now) and (end is None or now < end + leeway)


def _time(written: str | None) -> datetime | None:
    if written is None:
        return None
    try:
        time = datetime.fromisoformat(written)
    except ValueError as error:
        raise NotProven(f"{written[:50]!r} is no time") from error
    return time if time.tzinfo else time.replace(tzinfo=UTC)


def _claims(assertion: _Element, name_id: _Element) -> dict[str, Any]:
    subject = _text(name_id)
    if not 0 < len(subject) <= 255:
        raise NotProven("the assertion doesn't say who it is")
    if name_id.get("Format") == _TRANSIENT:
        raise NotProven("the provider calls people something else each time (transient)")
    said: dict[str, str] = {}
    for one in assertion.iterfind(f"{_ASSERTION}AttributeStatement/{_ASSERTION}Attribute"):
        value = one.find(f"{_ASSERTION}AttributeValue")
        if value is not None and len(value) == 0 and _text(value):
            said.setdefault(one.get("Name", "").lower(), _text(value))

    def first(names: tuple[str, ...]) -> str | None:
        return next((said[name] for name in names if name in said), None)

    both = " ".join(filter(None, (first(_FIRST_NAME), first(_LAST_NAME))))
    return {"sub": subject, "email": first(_EMAIL) or subject, "name": first(_NAME) or both}


def _only(parent: _Element, tag: str) -> _Element:
    found = parent.findall(tag)
    if len(found) != 1:
        raise NotProven(f"{len(found)} of {etree.QName(tag).localname}")
    return found[0]


def _text(element: _Element) -> str:
    # With something in between, only what comes before it would be read.
    if len(element):
        raise NotProven(f"more than text in {etree.QName(element).localname}")
    return (element.text or "").strip()


def _parse(content: bytes | str) -> _Element:
    """ValueError if it isn't XML, or has a DTD, which could make it something else."""
    # A text that was pasted may still say how the file was written.
    encoding = "utf-8" if isinstance(content, str) else None
    parser = etree.XMLParser(
        resolve_entities=False, no_network=True, remove_comments=True, encoding=encoding
    )
    try:
        root = etree.fromstring(content.encode() if isinstance(content, str) else content, parser)
    except etree.XMLSyntaxError as error:
        raise ValueError(f"no XML: {error}") from error
    if root.getroottree().docinfo.doctype:
        raise ValueError("it has a DTD")
    return root


async def load(url: str | None, text: str | None, *, private: bool = False) -> Provider:
    """The provider, from its metadata: the text, or what is at the address now. With `private`,
    that may be on this machine or network, also without TLS."""
    if url is None:
        return read_metadata(text or "", private=private)
    headers = {"Accept": "application/samlmetadata+xml, */*;q=0.1", "User-Agent": "Chargeweave"}
    try:
        status, answer = await request("GET", url, None, headers, private=private)
    except (NotAsked, TooLong) as error:
        raise Unreachable(str(error)) from error
    except (OSError, http.client.HTTPException) as error:  # a timeout is an OSError as well
        raise Unreachable(f"no answer: {error!r}") from error
    if status != 200:
        raise Unreachable(f"status {status}")
    return read_metadata(answer, private=private)


def read_metadata(content: bytes | str, *, private: bool = False) -> Provider:
    try:
        root = _parse(content)
    except ValueError as error:
        raise Unreachable(f"no metadata: {error}") from error
    found = [
        (entity.get("entityID"), role)
        for entity in root.iter(f"{_METADATA}EntityDescriptor")
        for role in entity.iterfind(f"{_METADATA}IDPSSODescriptor")
    ]
    if len(found) != 1:
        raise Unreachable(f"it describes {len(found)} providers")
    entity_id, role = found[0]
    if not entity_id:
        raise Unreachable("it doesn't say what the provider is called")
    schemes = ("https://", "http://") if private else ("https://",)
    urls = [
        url
        for one in role.iterfind(f"{_METADATA}SingleSignOnService")
        if one.get("Binding") == _REDIRECT and (url := one.get("Location", "")).startswith(schemes)
    ]
    if not urls:
        raise Unreachable("it has no https:// address to sign in at (HTTP-Redirect)")
    try:
        certificates = tuple(_certificates(role))
    except ValueError as error:
        raise Unreachable(f"it has a certificate that can't be read: {error}") from error
    if not certificates:
        raise Unreachable("it has no certificate to check signatures with")
    return Provider(entity_id=entity_id, sign_on_url=urls[0], certificates=certificates)


def _certificates(role: _Element) -> Iterator[x509.Certificate]:
    for key in role.iterfind(f"{_METADATA}KeyDescriptor"):
        if key.get("use", "signing") == "signing":
            for one in key.iter(f"{_SIGNATURE}X509Certificate"):
                yield x509.load_der_x509_certificate(base64.b64decode(one.text or ""))
