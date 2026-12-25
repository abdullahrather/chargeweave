"""Gives stations what they need for Plug and Charge: the organisation's root, and a certificate.

Each step is only taken when the station lacks something, so looking again does no harm.
"""

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from cryptography.fernet import Fernet, InvalidToken
from ocpp.exceptions import OCPPError
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from websockets import ConnectionClosed

from chargeweave.certificates import (
    Authority,
    BadRequestError,
    serial_of,
    sign_station,
)
from chargeweave.database import Sessions
from chargeweave.gateway.link import Link
from chargeweave.models import (
    AuthorityRow,
    ContractAuthority,
    Organisation,
    Station,
    StationCertificate,
)
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

EVERY = 24 * 60 * 60.0
AT_ONCE = 20
# It gets a new certificate so long before the old one ends.
AHEAD = timedelta(days=30)
# A station that loses its certificate, or doesn't say that it has one, isn't given one all the
# time.
SELDOM = timedelta(hours=20)
# Lets a station pass a car's contract on to us. The contracts name no service that says whether
# they are still good, so a station that may not do that turns the cars away.
CENTRAL_CHECK = "ISO15118Ctrlr.CentralContractValidationAllowed"

type Step = Literal["root", "request", "certificate", "look"]


class CertificateKeeper:
    def __init__(self, sessions: Sessions, vault: Fernet | None) -> None:
        self._sessions = sessions
        self._vault = vault
        self._turns = asyncio.Semaphore(AT_ONCE)

    @staticmethod
    def is_time(link: Link) -> bool:
        return time.monotonic() - link.certificates_looked_at > EVERY

    async def look(self, link: Link) -> bool:
        """Has the station get what it lacks. Returns whether there was anything to ask."""
        link.certificates_looked_at = time.monotonic()
        if not link.takes_certificates:
            return False
        async with link.looking_at_certificates, self._turns:
            found = await self._authority(link)
            if found is None:
                return False
            step: Step = "look"
            try:
                there = await link.installed_certificates()
                roots = await self._roots(link)
                for root, of_contracts in roots:
                    if serial_of(root) in there:
                        continue
                    step = "root"
                    answer = await link.install_root(root, of_contracts=of_contracts)
                    if answer != "Accepted":
                        await self._save(link, refused="root", answer=answer)
                        return True
                await self._save(link, has_root=True, looked_at=func.now())
                await self._forget_refusal(link)
                if any(of_contracts for _, of_contracts in roots):
                    await self._have_contracts_passed_on(link)
                if await self._needs_one(link, there):
                    step = "request"
                    answer = await link.have_it_ask()
                    if answer != "Accepted":
                        await self._save(link, refused="request", answer=answer)
            except OCPPError as error:
                await self._save(link, refused=step, answer=error.code)
            except (TimeoutError, ConnectionClosed) as error:
                log.info("station %s did not answer about certificates: %r", link.station.id, error)
        return True

    async def wants(self, link: Link) -> bool:
        """Whether a certificate would be signed for the station."""
        return await self._authority(link) is not None

    async def certify(self, link: Link, request: str) -> None:
        """Signs what the station has asked for, and brings it to the station."""
        async with link.sending_certificate:
            found = await self._authority(link)
            if found is None:
                return
            authority, organisation, identity = found
            try:
                issued = await asyncio.to_thread(
                    sign_station, request, authority, organisation, identity, datetime.now(UTC)
                )
            except BadRequestError as error:
                await self._save(link, refused="certificate", answer=str(error))
                return
            await self._save(
                link,
                serial=issued.serial,
                until=issued.until,
                issued_at=func.now(),
                installed_at=None,
            )
            try:
                answer = await link.bring_certificate(issued.chain)
            except OCPPError as error:
                answer = error.code
            except (TimeoutError, ConnectionClosed) as error:
                log.info("station %s did not take its certificate: %r", link.station.id, error)
                return
            if answer == "Accepted":
                await self._save(link, installed_at=func.now(), refused=None, answer=None)
            else:
                await self._save(link, refused="certificate", answer=answer)

    async def _authority(self, link: Link) -> tuple[Authority, str, str] | None:
        """With the names of the organisation and the station."""
        if self._vault is None:
            return None
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            rows = await db.execute(
                select(AuthorityRow, Organisation.name, Station.identity)
                .join(Organisation, Organisation.id == AuthorityRow.organisation_id)
                .join(Station, Station.organisation_id == Organisation.id)
                .where(Station.id == link.station.id)
            )
            found = rows.one_or_none()
        if found is None:
            return None
        row: AuthorityRow = found.AuthorityRow
        try:
            key = self._vault.decrypt(row.key)
        except InvalidToken:
            log.error("the key of an authority can't be read: is it another SECRETS_KEY?")
            return None
        return Authority(row.root, row.certificate, key), found.name, found.identity

    async def _roots(self, link: Link) -> list[tuple[str, bool]]:
        """That of the stations, and that of the cars' contracts if there are any."""
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            own = await db.get(AuthorityRow, link.station.organisation_id)
            contracts = await db.get(ContractAuthority, link.station.organisation_id)
        return [(one.root, one is contracts) for one in (own, contracts) if one]

    @staticmethod
    async def _have_contracts_passed_on(link: Link) -> None:
        """A station that doesn't know the setting may still do it, so that is no refusal."""
        try:
            answer = await link.change_setting(CENTRAL_CHECK, "true")
        except OCPPError as error:
            answer = error.code
        if answer != "Accepted":
            log.info("station %s keeps %s as it is: %s", link.station.id, CENTRAL_CHECK, answer)

    async def _needs_one(self, link: Link, there: set[str]) -> bool:
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            now = (await db.execute(select(func.now()))).scalar_one()
            known = await db.get(StationCertificate, link.station.id)
            if known is None or known.serial is None or known.until is None:
                return True
            if known.serial in there and known.installed_at is None:
                # The connection broke before it could say that it took the certificate.
                known.installed_at, known.refused, known.answer = now, None, None
        if known.serial in there and known.until - now > AHEAD:
            return False
        assert known.issued_at  # noqa: S101  # the database sees to it
        return bool(now - known.issued_at > SELDOM)

    async def _forget_refusal(self, link: Link) -> None:
        """Those steps work now. Whether the station takes a certificate shows with the next one."""
        row = StationCertificate
        async with self._sessions.begin() as db:
            await enter(db, link.station.organisation_id)
            await db.execute(
                update(row)
                .where(row.station_id == link.station.id, row.refused != "certificate")
                .values(refused=None, answer=None)
            )

    async def _save(self, link: Link, **values: Any) -> None:
        station = link.station
        async with self._sessions.begin() as db:
            await enter(db, station.organisation_id)
            if not await _still_there(db, link):
                return
            new = insert(StationCertificate).values(
                station_id=station.id, organisation_id=station.organisation_id, **values
            )
            await db.execute(
                new.on_conflict_do_update(
                    index_elements=[StationCertificate.station_id], set_=values
                )
            )


async def _still_there(db: AsyncSession, link: Link) -> bool:
    """Somebody may have turned it off, or deleted the station, in the meantime."""
    query = (
        select(Station.id)
        .join(AuthorityRow, AuthorityRow.organisation_id == Station.organisation_id)
        .where(Station.id == link.station.id)
        .with_for_update(read=True, key_share=True)
    )
    return await db.scalar(query) is not None
