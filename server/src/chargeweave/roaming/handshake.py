"""How two networks become partners in OCPI: they tell each other a token and where to ask.

One of them invites: it makes a token A and gives it to the other by hand. The other asks with it
what there is, sends a token B, and gets a token C in return. From then on, each shows the other's
token with every request, and A is worth nothing any more.

The specification is https://github.com/ocpi/ocpi, by the EVRoaming Foundation.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid7

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, Field, StringConstraints, TypeAdapter, ValidationError
from sqlalchemy import func, select, update

from chargeweave.config import Settings
from chargeweave.database import Sessions
from chargeweave.models import Organisation, Partner
from chargeweave.roaming.outside import NONE, Ask, PartnerError, partners_over_http
from chargeweave.roaming.versions import VERSIONS, spoken, understood
from chargeweave.security import new_token
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

Url = Annotated[str, StringConstraints(max_length=255, pattern=r"^https?://")]
Country = Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z]{2}$")]
Party = Annotated[str, StringConstraints(to_upper=True, pattern=r"^[A-Za-z0-9]{3}$")]


class BusinessDetails(BaseModel):
    name: Annotated[str, Field(max_length=100)]


class PartyRole(BaseModel):
    role: Literal["CPO", "EMSP", "HUB", "NAP", "NSP", "OTHER", "SCSP"]
    business_details: BusinessDetails
    party_id: Party
    country_code: Country


class Credentials(BaseModel):
    token: Annotated[str, StringConstraints(pattern=r"^[\x21-\x7e]{1,64}$")]
    url: Url
    roles: Annotated[list[PartyRole], Field(min_length=1, max_length=100)]


class Version(BaseModel):
    version: str
    url: Url


class Endpoint(BaseModel):
    identifier: str
    role: str
    url: Url


class VersionDetails(BaseModel):
    version: str
    endpoints: list[Endpoint]


class NoCommonVersion(PartnerError):
    pass


@dataclass(frozen=True)
class Offer:
    """What a partner's server says there is."""

    version: str
    endpoints: list[Endpoint]

    def credentials(self) -> str:
        for endpoint in self.endpoints:
            if endpoint.identifier == "credentials":
                return endpoint.url
        raise PartnerError("it has no credentials endpoint")


def _read[T](kind: type[T], data: Any) -> T:
    try:
        return TypeAdapter(kind).validate_python(data)
    except ValidationError as error:
        # Without what was wrong in it: a token could be.
        wrong = ", ".join(".".join(map(str, one["loc"])) for one in error.errors()[:5])
        raise PartnerError(f"not as OCPI wants it: {wrong or 'no data'}") from None


def endpoint_of(partner: Partner, module: str, role: str) -> str | None:
    for endpoint in partner.endpoints:
        if (endpoint["identifier"], endpoint["role"]) == (module, role):
            return endpoint["url"]
    return None


def route(organisation: Organisation, country: str, party: str) -> dict[str, str]:
    """From us to one of the partner's parties."""
    return {
        "OCPI-from-country-code": organisation.roaming_country or "",
        "OCPI-from-party-id": organisation.roaming_party or "",
        "OCPI-to-country-code": country,
        "OCPI-to-party-id": party,
    }


class Roaming:
    def __init__(self, sessions: Sessions, url: str, key: str, ask: Ask) -> None:
        self._sessions = sessions
        self.url = url.rstrip("/")
        self._secret = Fernet(key)
        self.ask = ask

    @property
    def versions_url(self) -> str:
        return f"{self.url}/versions"

    def seal(self, token: str) -> bytes:
        return self._secret.encrypt(token.encode())

    def open(self, sealed: bytes) -> str:
        try:
            return self._secret.decrypt(sealed).decode()
        except InvalidToken as error:
            raise PartnerError("ROAMING_KEY isn't the one it was saved with") from error

    def credentials(self, organisation: Organisation, token: str) -> dict[str, Any]:
        """Who we are, and the token that the partner has to show us."""
        return {
            "token": token,
            "url": self.versions_url,
            "roles": [
                {
                    "role": role,
                    "business_details": {"name": organisation.name[:100]},
                    "party_id": organisation.roaming_party,
                    "country_code": organisation.roaming_country,
                }
                for role in ("CPO", "EMSP")
            ],
        }

    async def tell(
        self,
        partner: Partner,
        method: str,
        url: str,
        body: Any = None,
        headers: Mapping[str, str] = NONE,
    ) -> Any:
        """Asks a partner in its version of OCPI, and gives what it said in ours."""
        token = self.open(partner.their_token or b"")
        said = await self.ask(method, url, token, spoken(partner.version, body), headers)
        return understood(partner.version, said)

    async def look(self, versions_url: str, token: str, among: Sequence[str] = VERSIONS) -> Offer:
        """What there is in the best of these versions that it speaks."""
        versions = _read(list[Version], await self.ask("GET", versions_url, token, None))
        urls = {one.version: one.url for one in versions}
        for version in among:
            if version in urls:
                details = _read(VersionDetails, await self.ask("GET", urls[version], token, None))
                return Offer(version, details.endpoints)
        raise NoCommonVersion(f"it doesn't speak OCPI {' or '.join(among)}")

    def told(self, theirs: Credentials, offer: Offer) -> dict[str, Any]:
        """What to remember of a partner that has introduced itself."""
        return {
            "state": "connected",
            "their_token": self.seal(theirs.token),
            "versions_url": theirs.url,
            "version": offer.version,
            "endpoints": [endpoint.model_dump() for endpoint in offer.endpoints],
            "roles": [
                {
                    "role": role.role,
                    "country_code": role.country_code,
                    "party_id": role.party_id,
                    "name": role.business_details.name,
                }
                for role in theirs.roles
            ],
        }

    async def join(self, organisation_id: UUID, name: str, url: str, token: str) -> UUID:
        """Takes up the invitation of a partner."""
        offer = await self.look(url, token)
        address = offer.credentials()
        partner_id = uuid7()
        ours, token_hash = new_token()
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            organisation = await db.get_one(Organisation, organisation_id)
            mine = self.credentials(organisation, ours)
            # Saved before it is sent: the partner uses it while it is still answering.
            db.add(
                Partner(
                    id=partner_id,
                    organisation_id=organisation_id,
                    name=name,
                    state="connecting",
                    token_hash=token_hash,
                )
            )
        try:
            theirs = _read(Credentials, await self.ask("POST", address, token, mine))
        except PartnerError:
            async with self._sessions.begin() as db:
                await enter(db, organisation_id)
                await db.delete(await db.get_one(Partner, partner_id))
            raise
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            told = self.told(theirs, offer) | {"connected_at": datetime.now(UTC)}
            await db.execute(update(Partner).where(Partner.id == partner_id).values(**told))
        return partner_id

    async def introduced(
        self,
        organisation_id: UUID,
        partner_id: UUID,
        shown: bytes,
        theirs: Credentials,
        version: str,
    ) -> dict[str, Any] | None:
        """A partner has sent its credentials, for the first time or new ones. Gives ours, or
        nothing if the token that it showed isn't good any more. The version is the one that it has
        chosen by where it sent them."""
        offer = await self.look(theirs.url, theirs.token, [version])
        ours, token_hash = new_token()
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            changed = await db.execute(
                update(Partner)
                # Somebody else may have been quicker with the same token.
                .where(Partner.id == partner_id, Partner.token_hash == shown)
                .values(
                    **self.told(theirs, offer),
                    token_hash=token_hash,
                    connected_at=func.coalesce(Partner.connected_at, func.now()),
                    # It may be another system now, that can be reached and has other things.
                    push_at=func.now(),
                    push_failures=0,
                    tokens_at=func.now(),
                    locations_at=func.now(),
                    tariffs_at=func.now(),
                    sessions_at=func.now(),
                    cdrs_at=func.now(),
                )
                .returning(Partner.id)
            )
            if changed.first() is None:
                return None
            organisation = await db.scalar(
                select(Organisation).where(Organisation.id == organisation_id)
            )
            assert organisation  # noqa: S101  # it was entered
            return self.credentials(organisation, ours)

    async def say_goodbye(self, partner: Partner) -> None:
        """Tells a partner that it is over. If it can't be told, its token is worth nothing here."""
        urls = [one["url"] for one in partner.endpoints if one["identifier"] == "credentials"]
        if partner.their_token and urls:
            try:
                await self.ask("DELETE", urls[0], self.open(partner.their_token), None)
            except PartnerError as error:
                log.warning("partner %s wasn't told that it is over: %s", partner.id, error)


def make_roaming(settings: Settings, sessions: Sessions, ask: Ask | None = None) -> Roaming | None:
    """Nothing without a key."""
    key = settings.roaming_key.get_secret_value()
    ask = ask or partners_over_http(private=settings.roaming_private_partners)
    return Roaming(sessions, settings.roaming_url, key, ask) if key else None
