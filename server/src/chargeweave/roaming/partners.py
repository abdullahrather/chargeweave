"""Roaming partners, as the owners of an organisation see them."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError

from chargeweave.accounts import Line
from chargeweave.models import Organisation, Partner
from chargeweave.problems import Problem, not_found, problems
from chargeweave.roaming.handshake import Country, NoCommonVersion, Party, Roaming, Url
from chargeweave.roaming.outside import PartnerError
from chargeweave.security import new_token
from chargeweave.tenancy import InOrganisation

router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Roaming"])

# ISO 3166-1, as words so that it takes ten lines and not 249.
COUNTRIES = frozenset(
    """
    AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR
    BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ
    EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW
    GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY
    KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV
    MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY
    QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG
    TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM
    ZW
    """.split()  # noqa: SIM905
)


def _exists(country: str) -> str:
    # UK, for one, doesn't. Strict partners would refuse whatever we tell them.
    if country not in COUNTRIES:
        raise ValueError("there is no such country in ISO 3166")
    return country


type PartnerState = Literal["invited", "connecting", "connected", "ended"]


class RoamingParty(BaseModel):
    """Who the organisation is to partners. National offices give these IDs out."""

    country: Country = Field(description="Such as DE.")
    party: Party = Field(description="Three letters or digits, such as NLD.")


class NewRoamingParty(RoamingParty):
    country: Annotated[Country, AfterValidator(_exists)] = Field(
        description="As in ISO 3166, such as DE."
    )


class RoamingOut(BaseModel):
    available: bool = Field(description="Whether this server is set up for roaming.")
    party: RoamingParty | None


class PartnerRole(BaseModel):
    role: str = Field(description="Such as CPO, who has stations, or EMSP, who has drivers.")
    country_code: str
    party_id: str
    name: str


class PartnerOut(BaseModel):
    id: UUID
    name: str
    state: PartnerState
    roles: list[PartnerRole]
    version: str | None = Field(description="Of OCPI.")
    created_at: datetime
    connected_at: datetime | None
    reachable: bool = Field(
        description="False if it couldn't be told lately what changed. It is told once it can."
    )


class NewPartner(BaseModel):
    name: Annotated[Line, Field(min_length=1)]


class PartnerInvitation(BaseModel):
    partner: PartnerOut
    url: str = Field(description="Where the partner begins.")
    token: str = Field(description="Only shown now. Good for one registration.")


class InvitedBy(NewPartner):
    url: Url = Field(description="The partner's address for OCPI versions.")
    token: Annotated[
        str, StringConstraints(strip_whitespace=True, pattern=r"^\s*[\x21-\x7e]{1,64}\s*$")
    ]


def _roaming(request: Request) -> Roaming:
    roaming: Roaming | None = request.app.state.roaming
    if roaming is None:
        raise Problem(409, "no_roaming", "This server isn't set up for roaming.")
    return roaming


IsRoaming = Annotated[Roaming, Depends(_roaming)]


def _describe(partner: Partner) -> PartnerOut:
    return PartnerOut.model_validate(partner, from_attributes=True)


@router.get(
    "/roaming",
    operation_id="getRoaming",
    summary="Who the organisation is to roaming partners (owners)",
    responses=problems(401, 403, 404, 422),
)
async def get_roaming(request: Request, tenant: InOrganisation) -> RoamingOut:
    async with tenant.may("partners.manage") as db:
        own = await db.get_one(Organisation, tenant.id)
        party = None
        if own.roaming_country and own.roaming_party:
            party = RoamingParty(country=own.roaming_country, party=own.roaming_party)
        return RoamingOut(available=request.app.state.roaming is not None, party=party)


@router.put(
    "/roaming",
    operation_id="setRoaming",
    summary="Say who the organisation is to roaming partners (owners)",
    description="Not while there are partners, because they know it by the old one "
    "(409 `has_partners`), and not what another organisation has already (409 `party_taken`).",
    responses=problems(401, 403, 404, 409, 422),
)
async def set_roaming(_: IsRoaming, tenant: InOrganisation, body: NewRoamingParty) -> RoamingParty:
    try:
        async with tenant.may("partners.manage", alone=True) as db:
            own = await db.get_one(Organisation, tenant.id, with_for_update=True)
            if (own.roaming_country, own.roaming_party) != (body.country, body.party):
                if await db.scalar(select(exists().where(Partner.state != "ended"))):
                    raise Problem(409, "has_partners", "Partners know you by the old one.")
                own.roaming_country, own.roaming_party = body.country, body.party
                tenant.record(db, "roaming.changed", party=f"{body.country}*{body.party}")
    except IntegrityError as error:
        raise Problem(409, "party_taken", "Another organisation has this party ID.") from error
    return body


@router.get(
    "/partners",
    operation_id="listPartners",
    summary="The roaming partners, by name (owners)",
    responses=problems(401, 403, 404, 422),
)
async def list_partners(tenant: InOrganisation) -> list[PartnerOut]:
    async with tenant.may("partners.manage") as db:
        query = (
            select(Partner)
            .where(Partner.organisation_id == tenant.id)
            .order_by(Partner.name, Partner.id)
        )
        return [_describe(partner) for partner in await db.scalars(query)]


async def _need_party(tenant: InOrganisation) -> None:
    async with tenant.may("partners.manage") as db:
        if not (await db.get_one(Organisation, tenant.id)).roaming_party:
            raise Problem(409, "no_party", "Say first who you are to partners.")


@router.post(
    "/partners",
    status_code=201,
    operation_id="invitePartner",
    summary="Invite a roaming partner (owners)",
    description="Gives an address and a token to hand to the partner, who registers with them.",
    responses=problems(401, 403, 404, 409, 422),
)
async def invite_partner(
    roaming: IsRoaming, tenant: InOrganisation, body: NewPartner
) -> PartnerInvitation:
    await _need_party(tenant)
    token, token_hash = new_token()
    async with tenant.may("partners.manage", alone=True) as db:
        partner = Partner(
            organisation_id=tenant.id, name=body.name, state="invited", token_hash=token_hash
        )
        db.add(partner)
        await db.flush()
        await db.refresh(partner)
        tenant.record(db, "partner.invited", name=body.name)
        described = _describe(partner)
    return PartnerInvitation(partner=described, url=roaming.versions_url, token=token)


@router.post(
    "/partners/join",
    status_code=201,
    operation_id="joinPartner",
    summary="Take up the invitation of a roaming partner (owners)",
    description="Registers with the partner's server at once. 409 `partner_unreachable` if that "
    "can't be reached or refuses, and `no_common_version` if it speaks neither OCPI 2.3.0 nor "
    "2.2.1.",
    responses=problems(401, 403, 404, 409, 422),
)
async def join_partner(roaming: IsRoaming, tenant: InOrganisation, body: InvitedBy) -> PartnerOut:
    await _need_party(tenant)
    try:
        partner_id = await roaming.join(tenant.id, body.name, body.url, body.token)
    except NoCommonVersion as error:
        raise Problem(
            409, "no_common_version", "It speaks neither OCPI 2.3.0 nor 2.2.1."
        ) from error
    except PartnerError as error:
        raise Problem(409, "partner_unreachable", f"The partner's server {error}") from error
    async with tenant.may("partners.manage", alone=True) as db:
        partner = await db.get_one(Partner, partner_id)
        tenant.record(db, "partner.connected", name=partner.name)
        return _describe(partner)


@router.delete(
    "/partners/{partner_id}",
    status_code=204,
    operation_id="endPartner",
    summary="End a partnership, or take one that isn't any more off the list (owners)",
    responses=problems(401, 403, 404, 409, 422),
)
async def end_partner(roaming: IsRoaming, tenant: InOrganisation, partner_id: UUID) -> None:
    async with tenant.may("partners.manage", alone=True) as db:
        partner = await db.scalar(
            select(Partner)
            .where(Partner.organisation_id == tenant.id, Partner.id == partner_id)
            .with_for_update()
        )
        if partner is None:
            raise not_found()
        if partner.state != "connected":
            await db.delete(partner)
            tenant.record(db, "partner.deleted", name=partner.name)
            return
        before = Partner(
            id=partner.id, their_token=partner.their_token, endpoints=partner.endpoints
        )
        partner.state, partner.token_hash, partner.their_token = "ended", None, None
        tenant.record(db, "partner.ended", name=partner.name)
    # It is over here, whatever the partner says.
    await roaming.say_goodbye(before)
