"""Sliding-window rate limiter for public visitor endpoints."""

import asyncio
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """In-memory async sliding-window rate limiter keyed by scope + identifier."""

    def __init__(self, *, max_requests: int = 30, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds

        async with self._lock:
            dq = self._buckets[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - dq[0])) + 1)
                return False, retry_after

            dq.append(now)
            return True, 0

    async def reset(self) -> None:
        async with self._lock:
            self._buckets.clear()


public_ask_rate_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)
