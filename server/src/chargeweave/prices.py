"""What electricity costs at the exchange, for every quarter of an hour.

German day-ahead prices, as the Bundesnetzagentur publishes them on SMARD.de under CC BY 4.0.
Tomorrow's are known in the early afternoon. Without them everything else goes on.
"""

import asyncio
import http.client
import logging
import urllib.request
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from chargeweave.accounts import RequireSignIn
from chargeweave.database import UNREACHABLE, Database, Sessions
from chargeweave.models import ExchangePrice
from chargeweave.problems import problems

log = logging.getLogger(__name__)

SOURCE = "https://www.smard.de/app/chart_data/4169/DE"
# Days begin at midnight there.
MARKET = ZoneInfo("Europe/Berlin")
QUARTER = timedelta(minutes=15)
# Tomorrow's prices are looked for from this hour on.
PUBLISHED = time(13)
# Seconds between two looks at what is missing.
EVERY = 600
TIMEOUT = 30
# A file holds a week. Three also bring back what was missed while the server was off.
WEEKS = 3
# Far more than a file has.
MOST_BYTES = 5_000_000

# What the exchange allows is well within these.
Euros = Annotated[Decimal, Field(ge=-100_000, le=100_000, allow_inf_nan=False)]
Milliseconds = Annotated[int, Field(ge=0, le=10**13, multiple_of=900_000)]


class _Index(BaseModel):
    timestamps: list[Milliseconds]


class _Week(BaseModel):
    # Without a price until it is published.
    series: list[tuple[Milliseconds, Euros | None]]


class Price(BaseModel):
    starts_at: datetime = Field(description="When its quarter of an hour begins.")
    euros_per_mwh: float


type Get = Callable[[str], bytes]


def download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=TIMEOUT) as answer:  # noqa: S310  # always SMARD
        return bytes(answer.read(MOST_BYTES))


def fetch(get: Get) -> dict[datetime, Decimal]:
    """The prices of the last weeks, and those already known of the days to come."""
    index = _Index.model_validate_json(get(f"{SOURCE}/index_quarterhour.json"))
    found = {}
    for week in sorted(index.timestamps)[-WEEKS:]:
        file = _Week.model_validate_json(get(f"{SOURCE}/4169_DE_quarterhour_{week}.json"))
        for at, euros in file.series:
            if euros is not None:
                found[datetime.fromtimestamp(at / 1000, UTC)] = euros
    return found


def midnight(now: datetime, days: int = 0) -> datetime:
    """When the market's day begins, or the one so many days later."""
    day = now.astimezone(MARKET).date() + timedelta(days=days)
    return datetime.combine(day, time(), MARKET).astimezone(UTC)


def quarter(at: datetime) -> datetime:
    """When its quarter of an hour begins."""
    at = at.astimezone(UTC)
    return at.replace(minute=at.minute // 15 * 15, second=0, microsecond=0)


def expected(prices: Mapping[datetime, float], now: datetime, slots: int) -> list[float]:
    """The prices from this quarter of an hour on, with a guess for those nobody knows yet."""
    times = [quarter(now) + number * QUARTER for number in range(slots)]
    return [prices[at] if at in prices else _guess(prices, at, now) for at in times]


def _guess(prices: Mapping[datetime, float], at: datetime, now: datetime) -> float:
    """The mean at the same time of the last seven days."""
    while at > now:
        at -= timedelta(days=1)
    days = [at - timedelta(days=day) for day in range(7)]
    known = [prices[day] for day in days if day in prices] or list(prices.values())
    return sum(known) / len(known)


class Keeper:
    """Gets the prices as soon as they are published."""

    def __init__(self, sessions: Sessions, get: Get = download) -> None:
        self._sessions = sessions
        self._get = get

    async def run(self) -> None:
        while True:
            try:
                await self.look(datetime.now(UTC))
            except (*UNREACHABLE, OSError, http.client.HTTPException, ValidationError) as error:
                log.warning("no new prices, trying again in %d minutes: %r", EVERY // 60, error)
            await asyncio.sleep(EVERY)

    async def look(self, now: datetime) -> None:
        """Asks for prices if there should be more than are known."""
        days = 2 if now.astimezone(MARKET).time() >= PUBLISHED else 1
        async with self._sessions.begin() as db:
            last = await db.scalar(select(func.max(ExchangePrice.starts_at)))
        if last and last + QUARTER >= midnight(now, days):
            return
        found = await asyncio.to_thread(fetch, self._get)
        if not found:
            return
        new = insert(ExchangePrice).values(
            [{"starts_at": at, "euros_per_mwh": euros} for at, euros in found.items()]
        )
        async with self._sessions.begin() as db:
            await db.execute(
                new.on_conflict_do_update(
                    index_elements=[ExchangePrice.starts_at],
                    set_={"euros_per_mwh": new.excluded.euros_per_mwh},
                    where=ExchangePrice.euros_per_mwh != new.excluded.euros_per_mwh,
                )
            )


router = APIRouter(prefix="/prices", tags=["Prices"])


@router.get(
    "",
    operation_id="listPrices",
    summary="Exchange prices of today and tomorrow",
    description="German day-ahead prices for every quarter of an hour, without grid fees and taxes."
    " Tomorrow's are there once they are published, in the early afternoon. Days begin at midnight"
    " in Berlin. Source: Bundesnetzagentur | SMARD.de, CC BY 4.0.",
    responses=problems(401),
)
async def list_prices(sessions: Database, _: RequireSignIn) -> list[Price]:
    async with sessions.begin() as db:
        rows = await db.scalars(
            select(ExchangePrice)
            .where(ExchangePrice.starts_at >= midnight(datetime.now(UTC)))
            .order_by(ExchangePrice.starts_at)
        )
        return [
            Price(starts_at=row.starts_at, euros_per_mwh=float(row.euros_per_mwh)) for row in rows
        ]
