"""The clock of a charging station."""

import time
from datetime import UTC, datetime, timedelta


class Clock:
    """It may be wrong and get more so, until the server tells the time."""

    def __init__(self, seconds_off: float = 0, drift: float = 0) -> None:
        self._off = seconds_off
        self._drift = drift  # seconds gained per second
        self._since = time.monotonic()
        self.corrections = 0

    def now(self) -> datetime:
        wrong = self._off + self._drift * (time.monotonic() - self._since)
        return datetime.now(UTC) + timedelta(seconds=wrong)

    def set(self, told: str) -> None:
        """A second more or less is not worth a jump."""
        time_there = datetime.fromisoformat(told)
        if abs((time_there - self.now()).total_seconds()) < 1:
            return
        self._off = (time_there - datetime.now(UTC)).total_seconds()
        self._since = time.monotonic()
        self.corrections += 1
