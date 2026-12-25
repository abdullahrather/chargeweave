"""Whether a car may charge with its contract (Plug and Charge)."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.certificates import ContractError, Hashes, check_contract, serial_in
from chargeweave.models import Card, ContractAuthority

type CertificateState = Literal[
    "Accepted",
    "CertificateExpired",
    "CertificateRevoked",
    "NoCertificateAvailable",
    "CertChainError",
    "ContractCancelled",
]


@dataclass(frozen=True)
class Proof:
    """What the station says about a car's certificate: all of it, or only what it is called."""

    chain: str | None = None
    hashes: Sequence[Hashes] = ()


async def state_of(
    db: AsyncSession, organisation_id: UUID, number: str, proof: Proof
) -> CertificateState | None:
    """Nothing if there is nothing to check: a contract of others that the station has checked."""
    card = await db.scalar(
        select(Card).where(Card.organisation_id == organisation_id, Card.number == number)
    )
    ours = card is not None and card.contract_serial is not None
    if not ours and proof.chain is None:
        return None
    authority = await db.get(ContractAuthority, organisation_id)
    if authority is None:
        return "CertChainError"
    if proof.chain is not None:
        try:
            serial = await asyncio.to_thread(
                check_contract, proof.chain, authority.certificate, number, datetime.now(UTC)
            )
        except ContractError as error:
            return error.state
    elif proof.hashes:
        found = serial_in(proof.hashes, authority.certificate)
        if found is None:
            return "CertChainError"
        serial = found
    else:
        return "NoCertificateAvailable"
    if card is None or not ours:
        return "ContractCancelled"
    if serial != card.contract_serial:
        return "CertificateRevoked"
    return "ContractCancelled" if card.blocked else "Accepted"
