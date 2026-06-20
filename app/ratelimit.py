"""In-memory per-client token-bucket rate limiter.

Suitable for a single-process deployment or as a first line of defence in
front of a shared store. For multi-replica deployments, swap the in-memory
buckets for a shared backend (e.g. Redis) while keeping the same interface.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status

from app.config import Settings, get_settings


class TokenBucket:
    """A single token bucket.

    Tokens refill continuously at ``rate`` tokens per second up to ``capacity``.
    Each accepted request consumes one token; when no tokens remain the request
    is rejected.
    """

    __slots__ = ("capacity", "rate", "_tokens", "_updated")

    def __init__(self, capacity: float, rate: float, now: float | None = None) -> None:
        self.capacity = capacity
        self.rate = rate
        self._tokens = capacity
        self._updated = now if now is not None else time.monotonic()

    def consume(self, tokens: float = 1.0, now: float | None = None) -> bool:
        """Attempt to consume ``tokens`` from the bucket.

        Args:
            tokens: Number of tokens to consume (default 1).
            now: Optional monotonic timestamp override (used in tests).

        Returns:
            ``True`` if the tokens were available and consumed, else ``False``.
        """

        current = now if now is not None else time.monotonic()
        elapsed = max(0.0, current - self._updated)
        self._updated = current
        # Refill, capped at capacity.
        self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
        if self._tokens >= tokens:
            self._tokens -= tokens
            return True
        return False


class RateLimiter:
    """Thread-safe registry of per-key token buckets."""

    def __init__(self, capacity: float, rate: float) -> None:
        """Initialise the limiter.

        Args:
            capacity: Maximum burst size (bucket capacity).
            rate: Sustained refill rate in tokens per second.
        """

        self.capacity = capacity
        self.rate = rate
        self._buckets: dict[str, TokenBucket] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        """Return whether a request identified by ``key`` is allowed."""

        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = TokenBucket(self.capacity, self.rate, now=now)
                self._buckets[key] = bucket
            return bucket.consume(1.0, now=now)


def _client_key(request: Request) -> str:
    """Derive a rate-limit key from the request's client IP."""

    if request.client and request.client.host:
        return request.client.host
    return "anonymous"


def build_rate_limiter(settings: Settings) -> RateLimiter:
    """Construct a :class:`RateLimiter` from application settings."""

    per_minute = max(1, settings.rate_limit_per_minute)
    return RateLimiter(capacity=float(per_minute), rate=per_minute / 60.0)


# Module-level limiter shared across requests; (re)built lazily so tests can
# override settings before first use.
_limiter: RateLimiter | None = None


def get_rate_limiter(settings: Settings = Depends(get_settings)) -> RateLimiter:
    """FastAPI dependency returning the shared rate limiter instance."""

    global _limiter
    if _limiter is None:
        _limiter = build_rate_limiter(settings)
    return _limiter


def reset_rate_limiter() -> None:
    """Discard the shared limiter so it is rebuilt on next use (test helper)."""

    global _limiter
    _limiter = None


def rate_limit(
    request: Request,
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> None:
    """FastAPI dependency that enforces the per-client rate limit.

    Raises:
        HTTPException: ``429 Too Many Requests`` when the bucket is exhausted.
    """

    key = _client_key(request)
    if not limiter.allow(key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please retry later.",
            headers={"Retry-After": "60"},
        )


# Re-exported for convenience in type hints / wiring.
RateLimitDependency = Callable[..., None]
