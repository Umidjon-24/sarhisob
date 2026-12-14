"""Time helpers: Tashkent local time, the Dec 31 recap window, and a per-chat cooldown."""
from __future__ import annotations

import math
import time
from datetime import datetime, timedelta, timezone

TASHKENT = timezone(timedelta(hours=5))  # Uzbekistan has no daylight saving time
RECAP_HOUR = 20


def to_local(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TASHKENT).replace(tzinfo=None)


def now_local() -> datetime:
    return to_local(datetime.now(timezone.utc))


def recap_due(local: datetime) -> int | None:
    """The year whose recap should go out now, or None."""
    if local.month == 12 and local.day == 31 and local.hour >= RECAP_HOUR:
        return local.year
    return None


class Cooldown:
    def __init__(self, seconds: int):
        self.seconds = seconds
        self._last: dict[int, float] = {}

    def wait_minutes(self, key: int, now: float | None = None) -> int:
        now = time.time() if now is None else now
        left = self.seconds - (now - self._last.get(key, -math.inf))
        return math.ceil(left / 60) if left > 0 else 0

    def hit(self, key: int, now: float | None = None) -> None:
        self._last[key] = time.time() if now is None else now
