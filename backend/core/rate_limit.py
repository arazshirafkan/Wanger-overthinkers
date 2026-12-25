import time
from collections import deque


class RateLimiter:
    """Sliding window in memory. Correct for one process each, which is how this is deployed."""

    MAX_KEYS = 50_000

    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = {}

    def wait_seconds(self, key: str, *, limit: int, seconds: int) -> int:
        """0 if this event is allowed, and then it counts. Otherwise how long to wait."""
        now = time.monotonic()
        events = self._events.setdefault(key, deque())
        while events and events[0] <= now - seconds:
            events.popleft()
        if len(events) >= limit:
            return max(1, int(events[0] + seconds - now) + 1)
        events.append(now)
        if len(self._events) > self.MAX_KEYS:
            # Forget the oldest keys rather than letting memory grow without bound.
            for old in list(self._events)[: self.MAX_KEYS // 10]:
                del self._events[old]
        return 0
