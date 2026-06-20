"""Unit tests for base62 encoding and the token-bucket rate limiter."""

from __future__ import annotations

import pytest

from app.ratelimit import RateLimiter
from app.shortener import BASE, decode, encode


@pytest.mark.parametrize("value", [0, 1, 61, 62, 63, 12345, 1_000_000, 2**40])
def test_base62_round_trip(value: int) -> None:
    assert decode(encode(value)) == value


def test_base62_known_values() -> None:
    assert encode(0) == "0"
    assert encode(1) == "1"
    assert encode(BASE) == "10"
    assert encode(BASE - 1) == "z"


def test_base62_codes_are_monotonic() -> None:
    """Successive ids yield codes that sort consistently with their integers."""

    codes = [encode(i) for i in range(1, 200)]
    assert len(set(codes)) == len(codes)  # all unique
    assert codes == sorted(codes, key=decode)


def test_encode_rejects_negative() -> None:
    with pytest.raises(ValueError):
        encode(-1)


def test_decode_rejects_invalid_characters() -> None:
    with pytest.raises(ValueError):
        decode("abc!")
    with pytest.raises(ValueError):
        decode("")


def test_rate_limiter_allows_n_then_blocks() -> None:
    """With capacity N and effectively no refill, allow N then block."""

    limiter = RateLimiter(capacity=5, rate=0.0)
    # Freeze time so no tokens refill between calls.
    now = 1000.0
    results = [limiter.allow("client-a", now=now) for _ in range(5)]
    assert all(results)
    assert limiter.allow("client-a", now=now) is False


def test_rate_limiter_is_per_client() -> None:
    limiter = RateLimiter(capacity=1, rate=0.0)
    now = 500.0
    assert limiter.allow("a", now=now) is True
    assert limiter.allow("a", now=now) is False
    # A different client has its own independent bucket.
    assert limiter.allow("b", now=now) is True


def test_rate_limiter_refills_over_time() -> None:
    limiter = RateLimiter(capacity=2, rate=1.0)  # 1 token/sec
    assert limiter.allow("c", now=0.0) is True
    assert limiter.allow("c", now=0.0) is True
    assert limiter.allow("c", now=0.0) is False
    # After 1 second one token has refilled.
    assert limiter.allow("c", now=1.0) is True
