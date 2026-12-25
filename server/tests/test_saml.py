"""Signing in with a provider that speaks SAML. What it shares with OpenID Connect is in
test_sso.py."""

import base64
import copy
from collections.abc import Callable
from typing import Any

import pytest
from lxml import etree
from signxml.algorithms import DigestAlgorithm, SignatureMethod
from sqlalchemy import Engine, text

from chargeweave import saml

from .conftest import Api
from .identity_provider import OTHER_RSA, IdentityProvider
from .saml_provider import HERE, OLD, OTHER, OWN, SAML, SamlProvider
from .test_sso import LENA, base, finish, members, mira, prove, provider, records, settings, start
from .test_sso import connect as connect_oidc

__all__ = ["base", "mira", "provider", "records"]  # fixtures
ASSERTION = f"{{{SAML}assertion}}Assertion"
SIGNATURE = "{http://www.w3.org/2000/09/xmldsig#}Signature"


@pytest.fixture
def idp(monkeypatch: pytest.MonkeyPatch) -> SamlProvider:
    one = SamlProvider()
    monkeypatch.setattr(saml, "request", one.request)
    return one


@pytest.fixture
def sso(api: Api, mira: str, base: str, records: dict[str, list[str]], idp: SamlProvider) -> str:
    prove(api, mira, base, records)
    connect(api, mira, base, metadata_url=idp.metadata_url)
    return base


def connect(api: Api, token: str, base: str, want: int = 204, **more: Any) -> Any:
    body = {"kind": "saml", "new_people": {"role": "viewer"}} | more
    status, answer = api.call("PUT", f"{base}/sso/provider", body, token)
    assert status == want, answer
    return answer


def sign_in(api: Api, idp: SamlProvider, email: str = LENA) -> Any:
    started = start(api, email)
    back = idp.visit(started["url"], email)
    code = api.post("/auth/sso/saml", 200, **back)["code"]
    return finish(api, started, {"state": back["relay_state"], "code": code})


def refused(api: Api, idp: SamlProvider) -> None:
    back = idp.visit(start(api)["url"], LENA)
    assert api.post("/auth/sso/saml", 400, **back)["code"] == "sso_failed"


@pytest.mark.parametrize("signed", ["Assertion", "Response"])
def test_somebody_new_signs_in(
    api: Api, sso: str, mira: str, idp: SamlProvider, signed: str
) -> None:
    idp.signed = signed
    user = sign_in(api, idp)["user"]
    assert (user["email"], user["name"], user["locale"]) == (LENA, "Lena Brandt", "de")
    assert members(api, mira, sso)[LENA] == "viewer"
    assert settings(api, mira, sso)["provider"]["worked_at"]
    # The same person, also when the address is another one by now.
    assert sign_in(api, idp, "lena.neu@nordlicht.example")["user"]["email"] == LENA


def test_how_it_is_set_up(api: Api, sso: str, mira: str, idp: SamlProvider) -> None:
    found = settings(api, mira, sso)
    assert found["saml_url"] == HERE
    assert found["provider"] == {
        "kind": "saml",
        "issuer": idp.entity_id,
        "client_id": None,
        "metadata_url": idp.metadata_url,
        "metadata_text": None,
        "new_people": {"role": "viewer", "own_role": None},
        "worked_at": None,
    }
    connect(api, mira, sso, metadata_text=idp.metadata())
    idp.down = True  # nobody asks it any more
    sign_in(api, idp)
    assert settings(api, mira, sso)["provider"]["metadata_text"] == idp.metadata()
    connect(api, mira, sso, 422)
    connect(api, mira, sso, 422, metadata_text="x", metadata_url=idp.metadata_url)
    connect(api, mira, sso, 422, metadata_url="https://a:b@login.example")
    connect(api, mira, sso, 422, metadata_text=idp.metadata(), new_people={"role": "owner"})


def test_metadata_that_is_no_good(api: Api, mira: str, base: str, idp: SamlProvider) -> None:
    role = "IDPSSODescriptor"
    for changes in (
        {role: "SPSSODescriptor"},
        {f'entityID="{idp.entity_id}"': ""},
        {"HTTP-Redirect": "SOAP"},
        {idp.sign_on_url: "http://login.example/sign-on"},
        {idp.sign_on_url: "javascript:alert(1)"},
        {'use="signing"': 'use="encryption"'},
        {"<ds:X509Certificate>": "<ds:X509Certificate>AAAA"},
        {"</md:EntityDescriptor>": ""},
        {'encoding="UTF-8"?>': 'encoding="UTF-8"?><!DOCTYPE x [<!ENTITY y "z">]>'},
        {f"</md:{role}>": f"</md:{role}><md:{role}/>"},
    ):
        idp.in_metadata = changes
        for how in ({"metadata_url": idp.metadata_url}, {"metadata_text": idp.metadata()}):
            answer = connect(api, mira, base, 409, **how)
            assert answer["code"] == "provider_unusable", changes
    connect(api, mira, base, 409, metadata_url="https://login.example/nothing")
    idp.in_metadata = {}
    idp.down = True
    connect(api, mira, base, 409, metadata_url=idp.metadata_url)


@pytest.mark.parametrize(
    "changes",
    [
        {f"{SAML}status:Success": f"{SAML}status:Responder"},
        {f"<saml:Issuer>{SamlProvider().entity_id}": "<saml:Issuer>https://other.example"},
        {"<saml:Audience>": "<saml:Audience>https://other.example/"},
        {"AudienceRestriction>": "OneTimeUse>"},
        {"</saml:Conditions>": "<saml:Condition/></saml:Conditions>"},
        {'<saml:Conditions NotBefore="': '<saml:Conditions NotBefore="x'},
        {'<saml:AuthnStatement AuthnInstant="': '<saml:Advice Id="'},
        {f'Recipient="{HERE}"': 'Recipient="https://other.example"'},
        {f'Recipient="{HERE}"': ""},
        {"SubjectConfirmationData InResponseTo=": "SubjectConfirmationData Other="},
        {'SubjectConfirmationData InResponseTo="': 'SubjectConfirmationData InResponseTo="x'},
        {f"{SAML}cm:bearer": f"{SAML}cm:sender-vouches"},
        {"SubjectConfirmation": "Other"},
        {"nameid-format:persistent": "nameid-format:transient"},
        {">person-1<": "><"},
        {">person-1<": f">{'x' * 256}<"},
        {">person-1<": ">person-1<b/>0<"},
        {">person-1<": ">person-1<?b?>0<"},
        {"saml:Assertion": "saml:EncryptedAssertion"},
        {"samlp:Response": "samlp:LogoutResponse"},
    ],
)
def test_an_answer_that_is_not_for_this(
    api: Api, sso: str, idp: SamlProvider, changes: dict[str, str]
) -> None:
    idp.before = changes
    if "saml:Assertion" in changes or "samlp:Response" in changes:
        idp.signed = "Response"
    refused(api, idp)


def test_times(api: Api, sso: str, idp: SamlProvider) -> None:
    for wrong in ({"begins": 120}, {"ends": -120}, {"confirmed_until": -120}):
        good = {name: getattr(idp, name) for name in wrong}
        vars(idp).update(wrong)
        refused(api, idp)
        vars(idp).update(good)
    # Clocks may differ a little.
    idp.begins, idp.ends, idp.confirmed_until = 30, -30, -30
    sign_in(api, idp)


def test_who_signed_it(api: Api, sso: str, mira: str, idp: SamlProvider) -> None:
    for wrong in (
        {"signed": "nothing"},
        {"key": OTHER_RSA},  # with our certificate next to it
        {"certificates": [OTHER]},
        {"certificates": [OLD]},
        {"method": SignatureMethod.RSA_SHA1},
        {"digest": DigestAlgorithm.SHA1},
    ):
        good = {name: getattr(idp, name) for name in wrong}
        vars(idp).update(wrong)
        refused(api, idp)
        vars(idp).update(good)
    # While it changes from one certificate to the next.
    idp.certificates = [OTHER, OWN]
    sign_in(api, idp)
    # It is another provider at the same address.
    idp.entity_id = "https://other.example"
    assert start(api, want=503)["code"] == "sso_unreachable"


def _change(root: Any) -> None:
    root.find(f"{ASSERTION}//{{{SAML}assertion}}NameID").text = "somebody else"


def _forged(root: Any) -> Any:
    """The assertion for somebody else, without its signature."""
    forged = copy.deepcopy(root.find(ASSERTION))
    forged.find(f".//{{{SAML}assertion}}NameID").text = "somebody else"
    forged.remove(forged.find(SIGNATURE))
    return forged


def _next_to_it(root: Any) -> None:
    forged = _forged(root)
    forged.set("ID", "_forged")
    root.insert(0, forged)


def _around_it(root: Any) -> None:
    """The signature moves to the forged one, and what it was made for hides inside."""
    good = root.find(ASSERTION)
    forged = _forged(root)
    forged.set("ID", "_forged")
    root.replace(good, forged)
    signature = good.find(SIGNATURE)
    forged.append(signature)
    etree.SubElement(signature, SIGNATURE.replace("Signature", "Object")).append(good)


def _same_id(root: Any) -> None:
    good = root.find(ASSERTION)
    forged = _forged(root)
    forged.append(good.find(SIGNATURE))
    root.replace(good, forged)
    root.find(f"{{{SAML}protocol}}Status").append(good)


@pytest.mark.parametrize("change", [_change, _next_to_it, _around_it, _same_id])
def test_what_was_not_signed_counts_for_nothing(
    api: Api, sso: str, idp: SamlProvider, change: Callable[[Any], None]
) -> None:
    idp.after = change
    refused(api, idp)


def test_a_comment_in_a_name_changes_nothing(
    api: Api, sso: str, idp: SamlProvider, owner: Engine
) -> None:
    """Signatures leave comments out, so anybody could add one, and cut the name short."""

    def comment(root: Any) -> None:
        name = root.find(f"{ASSERTION}//{{{SAML}assertion}}NameID")
        note = etree.Comment("x")
        name.text, note.tail = "per", "son-1"
        name.append(note)

    idp.after = comment
    sign_in(api, idp)
    with owner.connect() as db:
        assert db.scalar(text("SELECT subject FROM identities")) == "person-1"


def test_each_answer_is_good_once(
    api: Api, sso: str, mira: str, idp: SamlProvider, owner: Engine
) -> None:
    started, other = start(api), start(api)
    back = idp.visit(started["url"], LENA)
    state = back["relay_state"]
    # Not for another sign-in.
    theirs = idp.visit(other["url"], LENA)
    api.post("/auth/sso/saml", 400, **back | {"relay_state": theirs["relay_state"]})
    for nonsense in ("nonsense", f"{sso.split('/')[-1]}.x"):
        api.post("/auth/sso/saml", 400, **back | {"relay_state": nonsense})
    for nonsense in ("nonsense", base64.b64encode(b"<a/>").decode()):
        api.post("/auth/sso/saml", 400, **back | {"saml_response": nonsense})
    # Before the provider has said anything, there is no code.
    finish(api, other, {"state": theirs["relay_state"], "code": "x"}, 400)

    code = api.post("/auth/sso/saml", 200, **back)["code"]
    api.post("/auth/sso/saml", 400, **back)
    # Another browser gets nothing with it, and doesn't use it up.
    finish(api, {"browser_token": "x"}, {"state": state, "code": code}, 400)
    signed_in = finish(api, started, {"state": state, "code": code})
    assert signed_in["user"]["email"] == LENA
    finish(api, started, {"state": state, "code": code}, 400)

    late = start(api)
    back = idp.visit(late["url"], LENA)
    with owner.begin() as db:
        db.execute(text("UPDATE sso_sign_ins SET expires_at = now()"))
    api.post("/auth/sso/saml", 400, **back)


def test_a_wrong_code(api: Api, sso: str, idp: SamlProvider) -> None:
    started = start(api)
    back = idp.visit(started["url"], LENA)
    api.post("/auth/sso/saml", 200, **back)
    finish(api, started, {"state": back["relay_state"], "code": "x"}, 400)


def test_the_app_signs_in(api: Api, sso: str, idp: SamlProvider) -> None:
    started = api.post("/auth/sso", 200, email=LENA, locale="en", app=True)
    back = idp.visit(started["url"], LENA)
    assert back["relay_state"].endswith(".app")
    code = api.post("/auth/sso/saml", 200, **back)["code"]
    finish(api, started, {"state": back["relay_state"], "code": code})


def test_names_and_addresses(api: Api, sso: str, idp: SamlProvider) -> None:
    # Some only say the address, as the name.
    idp.name_id, idp.attributes = "jonas@nordlicht.example", {}
    user = sign_in(api, idp, "jonas@nordlicht.example")["user"]
    assert (user["email"], user["name"]) == ("jonas@nordlicht.example", "jonas")
    idp.name_id = "person-2"
    idp.attributes = {"Email": "", "displayName": "Kim Vogt", "firstName": "K"}
    assert sign_in(api, idp, "kim@nordlicht.example")["user"]["name"] == "Kim Vogt"
    # It is only believed for the domains.
    idp.name_id = "person-3"
    back = idp.visit((started := start(api))["url"], "ceo@other.example")
    code = api.post("/auth/sso/saml", 200, **back)["code"]
    answer = finish(api, started, {"state": back["relay_state"], "code": code}, 403)
    assert answer["code"] == "sso_wrong_address"


def test_from_one_protocol_to_the_other(
    api: Api, sso: str, mira: str, idp: SamlProvider, provider: IdentityProvider
) -> None:
    lena = sign_in(api, idp)["token"]
    started = start(api)
    back = idp.visit(started["url"], LENA)
    code = api.post("/auth/sso/saml", 200, **back)["code"]
    assert connect_oidc(api, mira, sso, provider, 409, client_secret=None)["code"] == (
        "secret_needed"
    )
    connect_oidc(api, mira, sso, provider)
    found = settings(api, mira, sso)["provider"]
    assert (found["kind"], found["metadata_url"]) == ("oidc", None)
    assert api.me(lena) == 401
    # What began there ends there.
    finish(api, started, {"state": back["relay_state"], "code": code}, 400)

    began = start(api)
    state = provider.visit(began["url"])["state"]
    answer = {"relay_state": state, "saml_response": back["saml_response"]}
    api.post("/auth/sso/saml", 400, **answer)
    connect(api, mira, sso, metadata_url=idp.metadata_url)
    assert settings(api, mira, sso)["provider"]["client_id"] is None
    api.post("/auth/sso/saml", 400, **answer)
    sign_in(api, idp)


def test_a_provider_that_fails(api: Api, sso: str, idp: SamlProvider) -> None:
    back = idp.visit(start(api)["url"], LENA)
    idp.down = True
    assert start(api, want=503)["code"] == "sso_unreachable"
    assert api.post("/auth/sso/saml", 503, **back)["code"] == "sso_unreachable"
