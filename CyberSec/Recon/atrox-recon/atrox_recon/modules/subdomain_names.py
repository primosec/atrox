from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from atrox_recon.domain.errors import InvalidTargetError
from atrox_recon.domain.target import is_within_domain, normalize_domain
from atrox_recon.domain.text import printable

WILDCARD_PREFIX = "*."
SAMPLE_LENGTH = 80


@dataclass(frozen=True, slots=True)
class CandidateSplit:
    valid: tuple[str, ...]
    discarded: tuple[str, ...]


def split_candidates(domain: str, names: Iterable[str]) -> CandidateSplit:
    valid: dict[str, None] = {}
    discarded: list[str] = []
    for raw in names:
        candidate = raw.strip().lower()
        if candidate.startswith(WILDCARD_PREFIX):
            candidate = candidate[len(WILDCARD_PREFIX) :]
        if not candidate:
            continue
        try:
            normalized = normalize_domain(candidate)
        except InvalidTargetError:
            discarded.append(printable(raw, SAMPLE_LENGTH))
            continue
        if normalized == domain:
            continue
        if is_within_domain(normalized, domain):
            valid[normalized] = None
        else:
            discarded.append(printable(raw, SAMPLE_LENGTH))
    return CandidateSplit(tuple(valid), tuple(discarded))
