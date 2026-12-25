import time
from collections import deque

from fastapi import HTTPException


class RateLimiter:
    """Sliding window in memory. Correct for one API process, which is how this is deployed."""

    MAX_KEYS = 50_000

    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = {}

    def check(self, key: str, *, limit: int, seconds: int) -> None:
        now = time.monotonic()
        events = self._events.setdefault(key, deque())
        while events and events[0] <= now - seconds:
            events.popleft()
        if len(events) >= limit:
            retry_after = max(1, int(events[0] + seconds - now) + 1)
            raise HTTPException(429, "Too many requests", {"Retry-After": str(retry_after)})
        events.append(now)
        if len(self._events) > self.MAX_KEYS:
            # Forget the oldest keys rather than letting memory grow without bound.
            for old in list(self._events)[: self.MAX_KEYS // 10]:
                del self._events[old]
