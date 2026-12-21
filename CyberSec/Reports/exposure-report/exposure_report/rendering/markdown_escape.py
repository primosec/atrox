from __future__ import annotations

import re

from exposure_report.domain.text import printable

DEFAULT_MAX_LENGTH = 300
SCHEME_SEPARATOR = "://"
DEFANGED_SCHEME_SEPARATOR = "[:]//"
DEFANGED_AT = "[@]"
DEFANGED_DOT = "[.]"
DOT_BETWEEN_NAME_PARTS = re.compile(r"(?<=[0-9A-Za-z])\.(?=[A-Za-z])")
LEADING_LIST_NUMBER = re.compile(r"^(\d{1,9})([.)])(?=\s|$)")
LEADING_MARKER = re.compile(r"^([-+=])(?=[\s+=-]|$)")
ENTITIES = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}
BACKSLASHED = frozenset("\\`*_[]|#~$")


def markdown_text(value: str, max_length: int = DEFAULT_MAX_LENGTH) -> str:
    escaped = "".join(_escape(character) for character in defang(printable(value, max_length)))
    return _guard_start(escaped)


def defang(value: str) -> str:
    return DOT_BETWEEN_NAME_PARTS.sub(
        DEFANGED_DOT, value.replace(SCHEME_SEPARATOR, DEFANGED_SCHEME_SEPARATOR).replace("@", DEFANGED_AT)
    )


def _escape(character: str) -> str:
    if character in ENTITIES:
        return ENTITIES[character]
    if character in BACKSLASHED:
        return f"\\{character}"
    return character


def _guard_start(value: str) -> str:
    guarded = LEADING_MARKER.sub(r"\\\1", value, count=1)
    return LEADING_LIST_NUMBER.sub(r"\1\\\2", guarded, count=1)
