"""Plug and Charge for an organisation's own stations and cars: the certificates it needs."""

import asyncio
from datetime import UTC, datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.cards import tell_stations
from chargeweave.certificates import ends, fingerprint, new_authority
from chargeweave.models import (
    AuthorityRow,
    Card,
    Organisation,
    Station,
    StationCertificate,
    sorted_as_read,
)
from chargeweave.problems import Problem, problems
from chargeweave.tenancy import InOrganisation

# Tells the gateways to look after the certificates of an organisation's stations.
CHANNEL = "station_certificates"

type Refused = Literal["root", "request", "certificate", "look"]


class RootOut(BaseModel):
    pem: str = Field(description="For the cars: they trust stations whose certificate it backs.")
    fingerprint: str = Field(description="SHA-256, in hex.")
    until: datetime


class StationCertificateOut(BaseModel):
    station_id: UUID
    station: str
    has_root: bool = Field(description="Whether it has the root too.")
    until: datetime | None = Field(
        description="When its certificate ends. It gets a new one 30 days before. Null without one."
    )
    refused: Refused | None = Field(
        description="What it didn't do. `look`: say what it has. `root`: take the root. `request`:"
        " ask for a certificate. `certificate`: take the one that was made for it, or ask for it"
        " so that it can be signed."
    )
    answer: str | None = Field(description="What it said to that, or what was wrong.")


class PlugAndCharge(BaseModel):
    root: RootOut | None = Field(description="Null while it is turned off.")
    stations: list[StationCertificateOut] = Field(
        description="Those that speak OCPP 2.0.1 or 2.1 and have been asked."
    )


def vault_of(request: Request) -> Fernet:
    vault: Fernet | None = request.app.state.vault
    if vault is None:
        raise Problem(409, "no_plug_and_charge", "This server isn't set up for certificates.")
    return vault


router = APIRouter(
    prefix="/organisations/{organisation_id}/plug-and-charge", tags=["Plug and Charge"]
)


@router.get(
    "",
    operation_id="getPlugAndCharge",
    summary="The certificates of the stations for ISO 15118",
    responses=problems(401, 404, 422),
)
async def get_plug_and_charge(tenant: InOrganisation) -> PlugAndCharge:
    async with tenant.as_anyone() as db:
        authority = await db.get(AuthorityRow, tenant.id)
        if authority is None:
            return PlugAndCharge(root=None, stations=[])
        return PlugAndCharge(root=_describe(authority), stations=await _stations(db, tenant.id))


@router.post(
    "",
    status_code=201,
    operation_id="turnOnPlugAndCharge",
    summary="Make a root for the organisation and give every station a certificate"
    " (owners and operators)",
    description="For the organisation's own stations and cars, not for the public: the root has to"
    " be put into every car. The stations need OCPP 2.0.1 or 2.1. It takes a server with"
    " `SECRETS_KEY` (409 `no_plug_and_charge`), and is only done once (409"
    " `plug_and_charge_is_on`).",
    responses=problems(401, 403, 404, 409, 422),
)
async def turn_on(tenant: InOrganisation, vault: Annotated[Fernet, Depends(vault_of)]) -> RootOut:
    async with tenant.may("network.manage", alone=True) as db:
        if await db.get(AuthorityRow, tenant.id):
            raise Problem(409, "plug_and_charge_is_on", "There is a root already.")
        name = await db.scalar(select(Organisation.name).where(Organisation.id == tenant.id))
        made = await asyncio.to_thread(new_authority, name or "", datetime.now(UTC))
        authority = AuthorityRow(
            organisation_id=tenant.id,
            root=made.root,
            certificate=made.certificate,
            key=vault.encrypt(made.key),
        )
        db.add(authority)
        tenant.record(db, "plug_and_charge.turned_on")
        await db.execute(select(func.pg_notify(CHANNEL, str(tenant.id))))
        return _describe(authority)


@router.delete(
    "",
    status_code=204,
    operation_id="turnOffPlugAndCharge",
    summary="Give up the root, for good (owners and operators)",
    description="Nothing can be signed with it any more. The certificates that the stations have"
    " count until they end, and turning it on again makes another root. The contracts of the cars"
    " are deleted.",
    responses=problems(401, 403, 404, 422),
)
async def turn_off(tenant: InOrganisation) -> None:
    async with tenant.may("network.manage", alone=True) as db:
        authority = await db.get(AuthorityRow, tenant.id)
        if authority:
            contracts = delete(Card).where(
                Card.organisation_id == tenant.id, Card.contract_serial.is_not(None)
            )
            if (await db.scalars(contracts.returning(Card.id))).all():
                await tell_stations(db, tenant.id)
            await db.delete(authority)
            tenant.record(db, "plug_and_charge.turned_off")


def _describe(authority: AuthorityRow) -> RootOut:
    return RootOut(
        pem=authority.root, fingerprint=fingerprint(authority.root), until=ends(authority.root)
    )


async def _stations(db: AsyncSession, organisation_id: UUID) -> list[StationCertificateOut]:
    rows = await db.execute(
        select(StationCertificate, Station.name)
        .join(Station, Station.id == StationCertificate.station_id)
        .where(StationCertificate.organisation_id == organisation_id)
        .order_by(sorted_as_read(Station.name), Station.id)
    )
    return [
        StationCertificateOut(
            station_id=one.station_id,
            station=name,
            has_root=one.has_root,
            until=one.until if one.installed_at else None,
            refused=cast("Refused | None", one.refused),
            answer=one.answer,
        )
        for one, name in rows
    ]
