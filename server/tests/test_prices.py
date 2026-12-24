"""Prices from the exchange, with files as SMARD has them."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import Engine, text

from chargeweave.database import Sessions
from chargeweave.prices import QUARTER, SOURCE, Keeper, fetch, midnight

from .conftest import Api

WEEK = timedelta(days=7)


def ms(at: datetime) -> int:
    return round(at.timestamp() * 1000)


class Smard:
    """Knows a price for every quarter of an hour up to a moment."""

    def __init__(self, monday: datetime, until: datetime) -> None:
        self.monday = monday
        self.until = until
        self.price = 81.25
        self.asked: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.asked.append(url)
        mondays = [self.monday + number * WEEK for number in range(-5, 1)]
        if url == f"{SOURCE}/index_quarterhour.json":
            return json.dumps({"timestamps": [ms(at) for at in mondays]}).encode()
        [begins] = [at for at in mondays if url == f"{SOURCE}/4169_DE_quarterhour_{ms(at)}.json"]
        times = [begins + number * QUARTER for number in range(7 * 96)]
        series = [[ms(at), self.price if at < self.until else None] for at in times]
        return json.dumps({"meta_data": {"version": 1}, "series": series}).encode()


def test_days_begin_in_berlin() -> None:
    assert midnight(datetime(2026, 7, 1, 22, 30, tzinfo=UTC)) == datetime(
        2026, 7, 1, 22, tzinfo=UTC
    )
    # The day the clocks go back has 25 hours.
    noon = datetime(2026, 10, 25, 12, tzinfo=UTC)
    assert midnight(noon, 1) - midnight(noon) == timedelta(hours=25)


def test_prices_are_asked_for_only_when_some_are_missing(api: Api, owner: Engine) -> None:
    # A Wednesday, before noon in Berlin.
    now = datetime(2026, 12, 9, 10, tzinfo=UTC)
    smard = Smard(midnight(now, -2), until=midnight(now, 1))

    async def look(sessions: Sessions) -> None:
        keeper = Keeper(sessions, smard)
        await keeper.look(now)
        # The index and three weeks.
        assert len(smard.asked) == 4
        await keeper.look(now + timedelta(hours=1))
        assert len(smard.asked) == 4
        # After 13:00 it wants tomorrow's, until they are there.
        await keeper.look(now + timedelta(hours=2))
        assert len(smard.asked) == 8
        smard.until, smard.price = midnight(now, 2), -5.5
        await keeper.look(now + timedelta(hours=3))
        await keeper.look(now + timedelta(hours=4))
        assert len(smard.asked) == 12

    api.in_server(look)
    with owner.connect() as db:
        rows = db.execute(
            text("SELECT min(starts_at), max(starts_at), count(*) FROM exchange_prices")
        ).one()
        prices = set(db.scalars(text("SELECT DISTINCT euros_per_mwh FROM exchange_prices")))
    first, last = midnight(now, -16), midnight(now, 2) - QUARTER
    assert tuple(rows) == (first, last, (last - first) / QUARTER + 1)
    # A price that was corrected is too.
    assert prices == {Decimal("-5.50")}


@pytest.mark.parametrize("price", ["NaN", "1e9", '"cheap"'])
def test_a_file_that_makes_no_sense_changes_nothing(price: str) -> None:
    def get(url: str) -> bytes:
        if url.endswith("index_quarterhour.json"):
            return b'{"timestamps": [0]}'
        return b'{"series": [[0, %b]]}' % price.encode()

    with pytest.raises(ValidationError):
        fetch(get)


def test_everyone_signed_in_sees_prices_from_today_on(api: Api, owner: Engine) -> None:
    token = api.account("mira@example.com")
    assert api.call("GET", "/prices", token=token) == (200, [])
    today = midnight(datetime.now(UTC))
    with owner.begin() as db:
        for at, euros in ((today - QUARTER, 1), (today + QUARTER, -2.5), (today, 80.1)):
            db.execute(
                text("INSERT INTO exchange_prices VALUES (:at, :euros)"), {"at": at, "euros": euros}
            )
    status, answer = api.call("GET", "/prices", token=token)
    assert status == 200
    found = [(datetime.fromisoformat(p["starts_at"]), p["euros_per_mwh"]) for p in answer]
    assert found == [(today, 80.1), (today + QUARTER, -2.5)]
