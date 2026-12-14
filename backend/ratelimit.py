"""In-memory sliding-window limits for sign-in and account creation.

Each password check costs a deliberate 600,000 PBKDF2 rounds, so unlimited attempts would let one client both guess
passwords and tie up the server. The limits live in memory: they reset when the backend restarts, which is fine for a
single-process local service.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable


class RateLimited(RuntimeError):
    def __init__(self, retry_after_s: float) -> None:
        self.retry_after_s = max(1, math.ceil(retry_after_s))
        minutes = math.ceil(self.retry_after_s / 60)
        wait = f"{self.retry_after_s} seconds" if self.retry_after_s < 90 else f"{minutes} minutes"
        super().__init__(f"Too many attempts. Try again in {wait}.")


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.window_s = window_s
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= self.window_s:
            hits.popleft()
        return hits

    def check(self, key: str) -> None:
        """Raise RateLimited if the key has used up its attempts."""
        with self._lock:
            now = self._clock()
            hits = self._prune(key, now)
            if len(hits) >= self.limit:
                raise RateLimited(self.window_s - (now - hits[0]))
            if not hits:
                self._hits.pop(key, None)

    def hit(self, key: str) -> None:
        with self._lock:
            now = self._clock()
            self._prune(key, now).append(now)
            if len(self._hits) > 10_000:
                # Forget quiet keys so a flood of distinct emails can't grow memory without bound.
                for stale in [k for k, v in self._hits.items() if not v or now - v[-1] >= self.window_s]:
                    del self._hits[stale]

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


class AuthLimits:
    """Failed sign-ins are limited per email and per client; account creation per client."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.failed_by_email = SlidingWindowLimiter(8, 15 * 60, clock)
        self.failed_by_client = SlidingWindowLimiter(30, 15 * 60, clock)
        self.registrations = SlidingWindowLimiter(10, 60 * 60, clock)

    def check_login(self, email: str, client: str) -> None:
        self.failed_by_email.check(email.strip().casefold())
        self.failed_by_client.check(client)

    def login_failed(self, email: str, client: str) -> None:
        self.failed_by_email.hit(email.strip().casefold())
        self.failed_by_client.hit(client)

    def login_succeeded(self, email: str) -> None:
        self.failed_by_email.reset(email.strip().casefold())

    def check_registration(self, client: str) -> None:
        self.registrations.check(client)

    def registered(self, client: str) -> None:
        self.registrations.hit(client)

