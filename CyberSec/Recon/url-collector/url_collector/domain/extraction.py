from __future__ import annotations

import html
import re
from dataclasses import dataclass

CANDIDATE = re.compile(r"(?<![A-Za-z0-9+.-])[A-Za-z][A-Za-z0-9+.-]{0,15}://[^\s\"'<>`{}|\\^]+")
ESCAPED_SLASH = "\\/"
TERMINATORS = re.compile(r"[\s\"'<>`]")
TRAILING_PUNCTUATION = ".,;:!?*"
CLOSING_PAIRS = {")": "(", "]": "[", "}": "{"}


@dataclass(frozen=True, slots=True)
class Extraction:
    candidates: tuple[str, ...]
    truncated: bool = False


def extract_candidates(text: str, limit: int) -> Extraction:
    found: list[str] = []
    for match in CANDIDATE.finditer(text.replace(ESCAPED_SLASH, "/")):
        if len(found) >= limit:
            return Extraction(tuple(found), truncated=True)
        candidate = clean_candidate(match.group(0))
        if candidate:
            found.append(candidate)
    return Extraction(tuple(found))


def clean_candidate(raw: str) -> str:
    candidate = html.unescape(raw) if "&" in raw else raw
    cut = TERMINATORS.search(candidate)
    if cut is not None:
        candidate = candidate[: cut.start()]
    return _trim_end(candidate)


def _trim_end(candidate: str) -> str:
    while candidate:
        last = candidate[-1]
        if last in TRAILING_PUNCTUATION:
            candidate = candidate[:-1]
            continue
        opening = CLOSING_PAIRS.get(last)
        if opening is not None and candidate.count(opening) < candidate.count(last):
            candidate = candidate[:-1]
            continue
        return candidate
    return candidate
