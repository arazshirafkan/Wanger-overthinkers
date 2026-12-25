from fastapi import HTTPException

from backend.core import rate_limit


class RateLimiter(rate_limit.RateLimiter):
    def check(self, key: str, *, limit: int, seconds: int) -> None:
        if wait := self.wait_seconds(key, limit=limit, seconds=seconds):
            raise HTTPException(429, "Too many requests", {"Retry-After": str(wait)})
