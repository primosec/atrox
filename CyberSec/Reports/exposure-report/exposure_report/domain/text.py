from __future__ import annotations

DEFAULT_MAX_LENGTH = 512
ELLIPSIS = "..."
LATIN1_LIMIT = 0x100


def printable(value: str, max_length: int = DEFAULT_MAX_LENGTH) -> str:
    cleaned = "".join(character if character.isprintable() else _escape(character) for character in value)
    return shorten(cleaned, max_length)


def shorten(value: str, max_length: int = DEFAULT_MAX_LENGTH) -> str:
    if len(value) <= max_length:
        return value
    return value[: max(0, max_length - len(ELLIPSIS))] + ELLIPSIS


def _escape(character: str) -> str:
    code = ord(character)
    if code < LATIN1_LIMIT:
        return f"\\x{code:02x}"
    return f"\\u{code:04x}"
