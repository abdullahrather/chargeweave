"""What charging costs drivers. Each list has versions, and what counted once is never changed."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import AwareDatetime, BaseModel, Field, NaiveDatetime
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.inventory import find_site, find_station
from chargeweave.models import PriceList, PriceListVersion, Site, Station, sorted_as_read
from chargeweave.organisations import Name
from chargeweave.prices import MARKET
from chargeweave.pricing import Cost, Currency, PartKind, Piece, Prices, cost
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation, Tenant


class PriceListIn(BaseModel):
    name: Name
    prices: Prices = Field(description="They count from now on.")


class PriceListName(BaseModel):
    name: Name


class VersionIn(BaseModel):
    prices: Prices
    valid_from: AwareDatetime | None = Field(None, description="Null: from now on.")


class PriceListVersionOut(BaseModel):
    id: UUID
    valid_from: datetime
    prices: Prices


class UsedAt(BaseModel):
    id: UUID
    name: str


class PriceListOut(BaseModel):
    id: UUID
    name: str
    usual: bool = Field(description="It counts wherever no other one is chosen.")
    sites: list[UsedAt] = Field(description="Those that have chosen it.")
    stations: list[UsedAt] = Field(description="Those that have, whatever their site has.")
    versions: list[PriceListVersionOut] = Field(description="The newest first.")


class Chosen(BaseModel):
    price_list_id: UUID | None = Field(description="Null: what counts anyway.")


class UsualIn(BaseModel):
    price_list_id: UUID


class Example(BaseModel):
    prices: Prices
    begins_at: NaiveDatetime = Field(description="By the clock in Germany.")
    kwh: Annotated[float, Field(ge=0, le=2000)]
    charging_minutes: Annotated[int, Field(ge=0, le=10_080)]
    idle_minutes: Annotated[int, Field(ge=0, le=10_080)] = 0


class CostSpan(BaseModel):
    begins: datetime
    ends: datetime
    quantity: float


class CostLine(BaseModel):
    part: int = Field(description="Which of the prices, counted from 0.")
    kind: PartKind
    price: float
    quantity: float = Field(description="Kilowatt-hours, hours, or 1 for the start.")
    amount: int = Field(description="In hundredths of the currency, with the tax.")
    spans: list[CostSpan] = Field(description="When how much of the quantity came together.")


class CostOut(BaseModel):
    currency: Currency
    lines: list[CostLine]
    total: int = Field(description="In hundredths of the currency, with the tax.")
    tax: int = Field(description="What of that is tax.")


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Prices for drivers"])


@router.get(
    "/price-lists",
    operation_id="listPriceLists",
    summary="All price lists",
    responses=problems(401, 404, 422),
)
async def list_price_lists(tenant: InOrganisation) -> list[PriceListOut]:
    async with tenant.may("business.see") as db:
        return await _describe(db, tenant.id)


@router.post(
    "/price-lists",
    status_code=201,
    operation_id="addPriceList",
    summary="Add a price list (owners and operators)",
    description="The first one becomes the usual one.",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_price_list(tenant: InOrganisation, body: PriceListIn) -> PriceListOut:
    async with tenant.may("prices.manage") as db:
        others = await db.scalar(
            select(func.count()).where(PriceList.organisation_id == tenant.id, PriceList.usual)
        )
        price_list = PriceList(organisation_id=tenant.id, name=body.name, usual=not others)
        db.add(price_list)
        await _flush(db)
        db.add(_version(tenant.id, price_list.id, datetime.now(UTC), body.prices))
        tenant.record(db, "price_list.added", name=body.name)
        await db.flush()
        return await _one(db, tenant.id, price_list.id)


@router.get(
    "/price-lists/{price_list_id}",
    operation_id="getPriceList",
    summary="One price list",
    responses=problems(401, 404, 422),
)
async def get_price_list(tenant: InOrganisation, price_list_id: UUID) -> PriceListOut:
    async with tenant.may("business.see") as db:
        return await _one(db, tenant.id, price_list_id)


@router.put(
    "/price-lists/{price_list_id}",
    operation_id="renamePriceList",
    summary="Rename a price list (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def rename_price_list(
    tenant: InOrganisation, price_list_id: UUID, body: PriceListName
) -> PriceListOut:
    async with tenant.may("prices.manage") as db:
        price_list = await _find(db, tenant.id, price_list_id)
        if price_list.name != body.name:
            tenant.record(db, "price_list.renamed", before=price_list.name, after=body.name)
            price_list.name = body.name
            await _flush(db)
        return await _one(db, tenant.id, price_list_id)


@router.delete(
    "/price-lists/{price_list_id}",
    status_code=204,
    operation_id="deletePriceList",
    summary="Delete a price list (owners and operators)",
    description="Where it was chosen, the usual one counts then. The usual one can't be deleted "
    "while there are others.",
    responses=problems(401, 403, 404, 409, 422),
)
async def delete_price_list(tenant: InOrganisation, price_list_id: UUID) -> None:
    async with tenant.may("prices.manage") as db:
        price_list = await _find(db, tenant.id, price_list_id)
        lists = await db.scalar(
            select(func.count()).where(
                PriceList.organisation_id == tenant.id, PriceList.deleted_at.is_(None)
            )
        )
        if price_list.usual and lists != 1:
            raise Problem(409, "price_list_usual", "Make another one the usual one first.")
        tenant.record(db, "price_list.deleted", name=price_list.name)
        # Only hidden, because sessions point at the prices they were charged by.
        price_list.usual, price_list.deleted_at = False, datetime.now(UTC)
        for where in (Site, Station):
            await db.execute(
                update(where)
                .where(where.organisation_id == tenant.id, where.price_list_id == price_list_id)
                .values(price_list_id=None)
            )


@router.post(
    "/price-lists/{price_list_id}/versions",
    status_code=201,
    operation_id="changePrices",
    summary="Set new prices, now or later (owners and operators)",
    description="What counted before stays as it was, for everything charged until then.",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_prices(
    tenant: InOrganisation, price_list_id: UUID, body: VersionIn
) -> PriceListOut:
    async with tenant.may("prices.manage") as db:
        price_list = await _find(db, tenant.id, price_list_id)
        now = datetime.now(UTC)
        valid_from = body.valid_from or now
        if valid_from < now:
            raise Problem(409, "in_the_past", "Prices can't be changed for the past.")
        db.add(_version(tenant.id, price_list_id, valid_from, body.prices))
        tenant.record(db, "prices.changed", name=price_list.name, valid_from=valid_from.isoformat())
        try:
            await db.flush()
        except IntegrityError as error:
            raise Problem(409, "prices_known", "There are prices for that moment.") from error
        return await _one(db, tenant.id, price_list_id)


@router.delete(
    "/price-lists/{price_list_id}/versions/{version_id}",
    status_code=204,
    operation_id="withdrawPrices",
    summary="Take back prices that don't count yet (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def withdraw_prices(tenant: InOrganisation, price_list_id: UUID, version_id: UUID) -> None:
    async with tenant.may("prices.manage") as db:
        price_list = await _find(db, tenant.id, price_list_id)
        this = (
            PriceListVersion.organisation_id == tenant.id,
            PriceListVersion.price_list_id == price_list_id,
            PriceListVersion.id == version_id,
        )
        if await db.scalar(select(PriceListVersion.id).where(*this)) is None:
            raise not_found()
        # The database lets nobody delete those that count already.
        gone = await db.scalar(delete(PriceListVersion).where(*this).returning(PriceListVersion.id))
        if gone is None:
            raise Problem(409, "in_the_past", "These prices count already.")
        tenant.record(db, "prices.withdrawn", name=price_list.name)


@router.put(
    "/usual-price-list",
    status_code=204,
    operation_id="setUsualPriceList",
    summary="Say what counts wherever nothing else is chosen (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def set_usual_price_list(tenant: InOrganisation, body: UsualIn) -> None:
    async with tenant.may("prices.manage") as db:
        price_list = await _find(db, tenant.id, body.price_list_id)
        if price_list.usual:
            return
        ours = PriceList.organisation_id == tenant.id
        await db.execute(update(PriceList).where(ours, PriceList.usual).values(usual=False))
        price_list.usual = True
        tenant.record(db, "price_list.usual", name=price_list.name)


@router.put(
    "/sites/{site_id}/price-list",
    status_code=204,
    operation_id="setPriceListOfSite",
    summary="Choose the price list of a site (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def set_price_list_of_site(tenant: InOrganisation, site_id: UUID, body: Chosen) -> None:
    async with tenant.may("prices.manage") as db:
        await _choose(db, tenant, await find_site(db, tenant.id, site_id), body)


@router.put(
    "/stations/{station_id}/price-list",
    status_code=204,
    operation_id="setPriceListOfStation",
    summary="Choose the price list of a station (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def set_price_list_of_station(tenant: InOrganisation, station_id: UUID, body: Chosen) -> None:
    async with tenant.may("prices.manage") as db:
        await _choose(db, tenant, await find_station(db, tenant.id, station_id), body)


@router.post(
    "/price-example",
    operation_id="workOutPrice",
    summary="What a stop would cost",
    description="Changes nothing. The car charges evenly, and then only stands there.",
    responses=problems(401, 404, 422),
)
async def work_out_price(tenant: InOrganisation, body: Example) -> CostOut:
    async with tenant.may("business.see"):
        pass
    begins = body.begins_at.replace(tzinfo=MARKET).astimezone(UTC)
    full = begins + timedelta(minutes=body.charging_minutes)
    pieces = [
        Piece(begins, full, Fraction(str(body.kwh))),
        Piece(full, full + timedelta(minutes=body.idle_minutes), doing="idle"),
    ]
    return shown(cost(body.prices, begins, pieces, MARKET))


async def prices_now(db: AsyncSession, site: Site, station: Station) -> Prices | None:
    """What a session that begins there now will cost. A trigger chooses the same for it."""
    usual = select(PriceList.id).where(
        PriceList.organisation_id == station.organisation_id, PriceList.usual
    )
    price_list_id = station.price_list_id or site.price_list_id or await db.scalar(usual)
    found = await db.scalar(
        select(PriceListVersion.prices)
        .where(
            PriceListVersion.organisation_id == station.organisation_id,
            PriceListVersion.price_list_id == price_list_id,
            PriceListVersion.valid_from <= func.now(),
        )
        .order_by(PriceListVersion.valid_from.desc())
        .limit(1)
    )
    return None if found is None else Prices.model_validate(found)


def shown(found: Cost) -> CostOut:
    return CostOut(
        currency=found.currency,
        lines=[
            CostLine(
                part=line.part,
                kind=line.kind,
                price=float(line.price),
                quantity=_about(line.quantity),
                amount=line.amount,
                spans=[
                    CostSpan(begins=one.begins, ends=one.ends, quantity=_about(one.quantity))
                    for one in line.spans
                ],
            )
            for line in found.lines
        ],
        total=found.total,
        tax=found.tax,
    )


def _about(quantity: Fraction) -> float:
    return round(float(quantity), 6)


def _version(
    organisation_id: UUID, price_list_id: UUID, valid_from: datetime, prices: Prices
) -> PriceListVersion:
    return PriceListVersion(
        organisation_id=organisation_id,
        price_list_id=price_list_id,
        valid_from=valid_from,
        prices=prices.model_dump(mode="json"),
    )


async def _choose(db: AsyncSession, tenant: Tenant, where: Site | Station, body: Chosen) -> None:
    if where.price_list_id == body.price_list_id:
        return
    if body.price_list_id:
        name = (await _find(db, tenant.id, body.price_list_id)).name
        tenant.record(db, "price_list.chosen", name=name, where=where.name)
    else:
        tenant.record(db, "price_list.unchosen", where=where.name)
    where.price_list_id = body.price_list_id


async def _find(db: AsyncSession, organisation_id: UUID, price_list_id: UUID) -> PriceList:
    """Locked, so that two changes come one after the other."""
    found = await db.scalar(
        select(PriceList)
        .where(
            PriceList.organisation_id == organisation_id,
            PriceList.id == price_list_id,
            PriceList.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if found is None:
        raise not_found()
    return found


async def _flush(db: AsyncSession) -> None:
    try:
        await db.flush()
    except IntegrityError as error:
        raise Problem(409, "price_list_known", "Another price list has this name.") from error


async def _one(db: AsyncSession, organisation_id: UUID, price_list_id: UUID) -> PriceListOut:
    found = await _describe(db, organisation_id, price_list_id)
    if not found:
        raise not_found()
    return found[0]


async def _describe(
    db: AsyncSession, organisation_id: UUID, only: UUID | None = None
) -> list[PriceListOut]:
    query = select(PriceList).where(
        PriceList.organisation_id == organisation_id, PriceList.deleted_at.is_(None)
    )
    if only:
        query = query.where(PriceList.id == only)
    lists = (await db.scalars(query.order_by(sorted_as_read(PriceList.name)))).all()
    ids = [one.id for one in lists]
    versions: defaultdict[UUID, list[PriceListVersionOut]] = defaultdict(list)
    for version in await db.scalars(
        select(PriceListVersion)
        .where(
            PriceListVersion.organisation_id == organisation_id,
            PriceListVersion.price_list_id.in_(ids),
        )
        .order_by(PriceListVersion.valid_from.desc())
    ):
        versions[version.price_list_id].append(
            PriceListVersionOut(
                id=version.id,
                valid_from=version.valid_from,
                prices=Prices.model_validate(version.prices),
            )
        )
    sites = await _used_at(db, organisation_id, Site, ids)
    stations = await _used_at(db, organisation_id, Station, ids)
    return [
        PriceListOut(
            id=one.id,
            name=one.name,
            usual=one.usual,
            sites=sites[one.id],
            stations=stations[one.id],
            versions=versions[one.id],
        )
        for one in lists
    ]


async def _used_at(
    db: AsyncSession, organisation_id: UUID, where: type[Site | Station], ids: Sequence[UUID]
) -> defaultdict[UUID | None, list[UsedAt]]:
    found: defaultdict[UUID | None, list[UsedAt]] = defaultdict(list)
    for row in await db.execute(
        select(where.price_list_id, where.id, where.name)
        .where(where.organisation_id == organisation_id, where.price_list_id.in_(ids))
        .order_by(sorted_as_read(where.name), where.id)
    ):
        found[row.price_list_id].append(UsedAt(id=row.id, name=row.name))
    return found
