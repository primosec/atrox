from __future__ import annotations

import re

_TERMINAL_SEQUENCES = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])")
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
ELLIPSIS = "..."


def strip_terminal_controls(text: str) -> str:
    return _CONTROL_CHARACTERS.sub("", _TERMINAL_SEQUENCES.sub("", text))


def shorten(text: str, max_length: int) -> str:
    if len(text) <= max_length:
        return text
    return f"{text[: max_length - len(ELLIPSIS)]}{ELLIPSIS}"
