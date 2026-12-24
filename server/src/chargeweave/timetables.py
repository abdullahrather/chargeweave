"""When a car leaves, and what it should have got by then.

What someone said about this very session counts first, then the timetable of the vehicle, then what
is usual at the site.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any, Literal, Protocol, Self

from pydantic import BaseModel, Field, field_validator, model_validator

from chargeweave.prices import MARKET

type Source = Literal["hand", "timetable", "site"]

# A vehicle that is still there so long after its time isn't late: it stays until the next one.
LATE = timedelta(hours=2)
# A regular week, and one day more because today's departure may be over.
AHEAD = 8
# Some of what the meter counts becomes heat and never reaches the battery: about 10 to 15 %. Too
# little here would leave vans short, and too much only lets them be ready sooner.
LOSSES = 1.15


class ExceptionalDay(BaseModel):
    day: date
    leaves_at: time | None = Field(description="Null: it doesn't leave that day.")

    _local = field_validator("leaves_at")(lambda at: _without_zone(at))


class Timetable(BaseModel):
    """When a vehicle leaves, by the clock in Germany, and what it needs each time."""

    leaves_at: Annotated[list[time | None], Field(min_length=7, max_length=7)] = Field(
        description="From Monday to Sunday. Null: it doesn't leave that day."
    )
    percent: Annotated[int, Field(ge=1, le=100)] | None = Field(
        None, description="How full its battery has to be. Either this or `kwh`."
    )
    kwh: Annotated[int, Field(ge=1, le=2000)] | None = Field(
        None, description="What it has to get while it is plugged in."
    )
    exceptions: Annotated[list[ExceptionalDay], Field(max_length=100)] = Field(
        [], description="Days that count instead of the usual ones. Those that are over go away."
    )

    @field_validator("leaves_at")
    @classmethod
    def _local(cls, times: list[time | None]) -> list[time | None]:
        return [_without_zone(at) for at in times]

    @field_validator("exceptions")
    @classmethod
    def _each_day_once(cls, days: list[ExceptionalDay]) -> list[ExceptionalDay]:
        if len({one.day for one in days}) < len(days):
            raise ValueError("a day is there twice")
        return sorted(days, key=lambda one: one.day)

    @model_validator(mode="after")
    def _one_need(self) -> Self:
        if (self.percent is None) == (self.kwh is None):
            raise ValueError("either percent or kwh")
        return self

    def next_departure(self, after: datetime) -> datetime | None:
        """The first one after that moment, if there is any within a week."""
        exceptions = {one.day: one.leaves_at for one in self.exceptions}
        first = after.astimezone(MARKET).date()
        for number in range(AHEAD):
            day = first + timedelta(days=number)
            at = exceptions.get(day, self.leaves_at[day.weekday()])
            if at is None:
                continue
            leaves = datetime.combine(day, at, MARKET).astimezone(UTC)
            if leaves > after:
                return leaves
        return None


def _without_zone(at: time | None) -> time | None:
    if at and at.tzinfo:
        raise ValueError("the clock in Germany counts")
    return at and at.replace(second=0, microsecond=0)


class Session(Protocol):
    """What has to be known of a session."""

    @property
    def started_at(self) -> datetime: ...
    @property
    def leaves_at(self) -> datetime | None: ...
    @property
    def wanted_kwh(self) -> int | None: ...
    @property
    def soc(self) -> Any: ...


@dataclass(frozen=True)
class Need:
    leaves_at: datetime
    # Since the session began.
    kwh: float
    source: Source
    percent: int | None = None
    # The station doesn't say how full the battery is, so it counts as empty.
    level_unknown: bool = False


def need(
    session: Session,
    got_kwh: float,
    now: datetime,
    *,
    timetable: Mapping[str, Any] | None,
    battery_kwh: int | None,
    stay_hours: int | None,
    stay_kwh: int | None,
) -> Need | None:
    """None if nobody knows, and then the car doesn't wait."""
    if session.leaves_at and session.wanted_kwh:
        return Need(session.leaves_at, session.wanted_kwh, "hand")
    if timetable:
        table = Timetable.model_validate(timetable)
        leaves_at = table.next_departure(max(session.started_at, now - LATE))
        if leaves_at and table.kwh:
            return Need(leaves_at, table.kwh, "timetable")
        if leaves_at and table.percent and battery_kwh:
            if session.soc is None:
                full = table.percent / 100 * battery_kwh * LOSSES
                return Need(leaves_at, full, "timetable", table.percent, level_unknown=True)
            missing = max(table.percent - float(session.soc), 0) / 100 * battery_kwh * LOSSES
            return Need(leaves_at, got_kwh + missing, "timetable", table.percent)
    if stay_hours and stay_kwh:
        return Need(session.started_at + timedelta(hours=stay_hours), stay_kwh, "site")
    return None
