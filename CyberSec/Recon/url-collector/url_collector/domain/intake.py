from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from url_collector.domain.hosts import DomainScope
from url_collector.domain.urls import CollectedUrl, Rejection, normalize_url


class Discard(Enum):
    DUPLICATE = "duplicate"
    OUT_OF_SCOPE = "out_of_scope"
    REFUSED_SCHEME = "refused_scheme"
    INVALID = "invalid"
    TOO_LONG = "too_long"
    OVER_LIMIT = "over_limit"

    @property
    def label(self) -> str:
        return DISCARD_LABELS[self]


DISCARD_LABELS = {
    Discard.DUPLICATE: "repetida(s)",
    Discard.OUT_OF_SCOPE: "fora do escopo",
    Discard.REFUSED_SCHEME: "com esquema recusado (só http e https)",
    Discard.INVALID: "inválida(s)",
    Discard.TOO_LONG: "longa(s) demais",
    Discard.OVER_LIMIT: "além do limite de URLs",
}
REJECTIONS = {
    Rejection.SCHEME: Discard.REFUSED_SCHEME,
    Rejection.INVALID: Discard.INVALID,
    Rejection.TOO_LONG: Discard.TOO_LONG,
}


@dataclass(frozen=True, slots=True)
class IntakeSummary:
    candidates: int = 0
    unique: int = 0
    discarded: tuple[tuple[Discard, int], ...] = ()
    credentials_removed: int = 0

    def count(self, reason: Discard) -> int:
        return next((total for discard, total in self.discarded if discard is reason), 0)


class UrlIntake:
    def __init__(self, scope: DomainScope | None, max_urls: int) -> None:
        self._scope = scope
        self._max_urls = max_urls
        self._urls: dict[str, CollectedUrl] = {}
        self._discarded: Counter[Discard] = Counter()
        self._candidates = 0
        self._credentials = 0

    def add(self, candidate: str) -> bool:
        self._candidates += 1
        outcome = normalize_url(candidate)
        if isinstance(outcome, Rejection):
            return self._discard(REJECTIONS[outcome])
        if self._scope is not None and not self._scope.contains(outcome.host):
            return self._discard(Discard.OUT_OF_SCOPE)
        if outcome.had_credentials:
            self._credentials += 1
        if outcome.url in self._urls:
            return self._discard(Discard.DUPLICATE)
        if len(self._urls) >= self._max_urls:
            return self._discard(Discard.OVER_LIMIT)
        self._urls[outcome.url] = outcome
        return True

    def add_all(self, candidates: Iterable[str]) -> int:
        return sum(1 for candidate in candidates if self.add(candidate))

    @property
    def urls(self) -> tuple[CollectedUrl, ...]:
        return tuple(self._urls.values())

    def summary(self) -> IntakeSummary:
        return IntakeSummary(
            candidates=self._candidates,
            unique=len(self._urls),
            discarded=tuple((reason, self._discarded[reason]) for reason in Discard if self._discarded[reason]),
            credentials_removed=self._credentials,
        )

    def _discard(self, reason: Discard) -> bool:
        self._discarded[reason] += 1
        return False
