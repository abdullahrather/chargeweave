"""Contracts of cars, with which they charge by being plugged in (Plug and Charge).

A contract is a card that a car holds: its number is the eMAID, and the car proves that it is its
own with a certificate.
"""

import asyncio
import secrets
import string
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.cards import CardOut, find_card, out, tell_stations, vehicle_name
from chargeweave.certificates import Authority, Contract, new_contract, new_contract_authority
from chargeweave.models import AuthorityRow, Card, ContractAuthority, Organisation
from chargeweave.organisations import Name
from chargeweave.plug_and_charge import CHANNEL, vault_of
from chargeweave.problems import Problem, problems
from chargeweave.tenancy import InOrganisation, Tenant
from chargeweave.vehicles import card_moved

# For organisations without a name among networks. No country has this code.
NOBODY = ("XX", "PNC")

type Vault = Annotated[Fernet, Depends(vault_of)]


class ContractIn(BaseModel):
    label: Name = Field(description="Whose it is, or what for.")
    vehicle_id: UUID | None = Field(None, description="The vehicle it belongs to, if any.")


class ContractOut(BaseModel):
    card: CardOut
    certificate: str = Field(description="PEM: the car's own, then that of who signed it.")
    key: str = Field(description="PEM. It is shown only this once, and isn't kept.")
    root: str = Field(description="PEM: what the certificate leads up to.")


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Plug and Charge"])


@router.post(
    "/contracts",
    status_code=201,
    operation_id="addContract",
    summary="Make a contract for a car (owners and operators)",
    description="It is a card whose number is the contract's eMAID. The certificate, the key and"
    " the root of the stations have to be put into the car. It is good for two years at the"
    " organisation's own stations with OCPP 2.0.1 or 2.1. 409 `plug_and_charge_is_off` if there is"
    " no root yet.",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_contract(tenant: InOrganisation, vault: Vault, body: ContractIn) -> ContractOut:
    async with tenant.may("fleet.manage", alone=True) as db:
        authority, organisation = await _authority(db, tenant, vault)
        vehicle = await vehicle_name(db, tenant.id, body.vehicle_id)
        party = (organisation.roaming_country, organisation.roaming_party)
        emaid = _new_emaid(party if organisation.roaming_party else NOBODY)
        made = await _sign(authority, organisation, emaid)
        card = Card(
            organisation_id=tenant.id,
            number=emaid,
            label=body.label,
            vehicle_id=body.vehicle_id,
            expires_at=made.until,
            contract_serial=made.serial,
            contract_ends_at=made.until,
        )
        db.add(card)
        tenant.record(db, "contract.added", label=body.label)
        await db.flush()
        await tell_stations(db, tenant.id)
        if card.vehicle_id:
            await card_moved(db, card)
        return _show(out(card, vehicle), made, authority)


@router.post(
    "/contracts/{card_id}/renew",
    operation_id="renewContract",
    summary="Give a contract a new key and certificate (owners and operators)",
    description="The ones before stop counting at once.",
    responses=problems(401, 403, 404, 409, 422),
)
async def renew_contract(tenant: InOrganisation, vault: Vault, card_id: UUID) -> ContractOut:
    async with tenant.may("fleet.manage", alone=True) as db:
        card = await find_card(db, tenant.id, card_id)
        if card.contract_serial is None:
            raise Problem(409, "not_a_contract", "This card isn't a contract of a car.")
        authority, organisation = await _authority(db, tenant, vault)
        made = await _sign(authority, organisation, card.number)
        card.contract_serial, card.contract_ends_at = made.serial, made.until
        card.expires_at = made.until
        tenant.record(db, "contract.renewed", label=card.label)
        await tell_stations(db, tenant.id)
        return _show(out(card, await vehicle_name(db, tenant.id, card.vehicle_id)), made, authority)


async def _authority(
    db: AsyncSession, tenant: Tenant, vault: Fernet
) -> tuple[Authority, Organisation]:
    """It is made with the first contract."""
    organisation = await db.get_one(Organisation, tenant.id)
    if await db.get(AuthorityRow, tenant.id) is None:
        raise Problem(409, "plug_and_charge_is_off", "Turn on Plug and Charge first.")
    row = await db.get(ContractAuthority, tenant.id)
    if row:
        try:
            key = vault.decrypt(row.key)
        except InvalidToken as error:
            text = "This server has another SECRETS_KEY than the one that made the root."
            raise Problem(409, "no_plug_and_charge", text) from error
        return Authority(row.root, row.certificate, key), organisation
    made = await asyncio.to_thread(new_contract_authority, organisation.name, datetime.now(UTC))
    db.add(
        ContractAuthority(
            organisation_id=tenant.id,
            root=made.root,
            certificate=made.certificate,
            key=vault.encrypt(made.key),
        )
    )
    # The stations need the root.
    await db.execute(select(func.pg_notify(CHANNEL, str(tenant.id))))
    return made, organisation


async def _sign(authority: Authority, organisation: Organisation, emaid: str) -> Contract:
    return await asyncio.to_thread(
        new_contract, authority, organisation.name, emaid, datetime.now(UTC)
    )


def _new_emaid(party: tuple[str | None, str | None]) -> str:
    """Country, provider, C for contract, and a number that nobody can guess."""
    signs = string.ascii_uppercase + string.digits
    return f"{party[0]}{party[1]}C{''.join(secrets.choice(signs) for _ in range(8))}"


def _show(card: CardOut, made: Contract, authority: Authority) -> ContractOut:
    return ContractOut(card=card, certificate=made.chain, key=made.key, root=authority.root)
