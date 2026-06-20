"""Base62 encoding utilities for generating short codes from integer IDs.

Short codes are a base62 representation of a link's auto-incrementing primary
key. This keeps codes compact, collision-free, and monotonically increasing
without needing a separate lookup or random-retry loop.
"""

from __future__ import annotations

# Digits 0-9, uppercase A-Z, lowercase a-z -> 62 symbols.
ALPHABET: str = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
BASE: int = len(ALPHABET)
_INDEX: dict[str, int] = {char: i for i, char in enumerate(ALPHABET)}


def encode(number: int) -> str:
    """Encode a non-negative integer into a base62 string.

    Args:
        number: A non-negative integer (typically a database primary key).

    Returns:
        The base62-encoded short code. ``0`` encodes to ``"0"``.

    Raises:
        ValueError: If ``number`` is negative.
    """

    if number < 0:
        raise ValueError("number must be non-negative")
    if number == 0:
        return ALPHABET[0]

    digits: list[str] = []
    while number > 0:
        number, remainder = divmod(number, BASE)
        digits.append(ALPHABET[remainder])
    return "".join(reversed(digits))


def decode(code: str) -> int:
    """Decode a base62 string back into its integer value.

    Args:
        code: A non-empty base62 string.

    Returns:
        The decoded integer.

    Raises:
        ValueError: If ``code`` is empty or contains invalid characters.
    """

    if not code:
        raise ValueError("code must be a non-empty string")

    number = 0
    for char in code:
        try:
            number = number * BASE + _INDEX[char]
        except KeyError as exc:
            raise ValueError(f"invalid base62 character: {char!r}") from exc
    return number
