from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from url_collector.domain.errors import InvalidInputError
from url_collector.domain.hosts import DomainScope, parse_domain

MAX_INPUT_BYTES = 16 * 1_024 * 1_024
MAX_CANDIDATES_PER_SOURCE = 200_000
MAX_URLS = 50_000
WAYBACK_LIMIT_RANGE = (1, 50_000)
WAYBACK_TIMEOUT_RANGE = (5, 120)
DEFAULT_WAYBACK_LIMIT = 5_000
DEFAULT_WAYBACK_TIMEOUT = 60


@dataclass(frozen=True, slots=True)
class CollectionOptions:
    input_path: Path | None = None
    domain: str | None = None
    include_subdomains: bool = False
    wayback: bool = False
    wayback_limit: int = DEFAULT_WAYBACK_LIMIT
    wayback_timeout: int = DEFAULT_WAYBACK_TIMEOUT
    export_dir: Path | None = None

    def __post_init__(self) -> None:
        _check("limite de linhas da Wayback Machine", self.wayback_limit, WAYBACK_LIMIT_RANGE)
        _check("tempo da consulta à Wayback Machine (s)", self.wayback_timeout, WAYBACK_TIMEOUT_RANGE)
        if self.input_path is None and not self.wayback:
            raise InvalidInputError("Informe pelo menos uma fonte: --input com um arquivo, --wayback ou as duas")
        if self.wayback and not self.domain:
            raise InvalidInputError("A consulta à Wayback Machine exige o domínio em --domain")
        if self.include_subdomains and not self.domain:
            raise InvalidInputError("--subdomains só faz sentido com --domain")

    def scope(self) -> DomainScope | None:
        if not self.domain:
            return None
        return DomainScope(parse_domain(self.domain), self.include_subdomains)


def _check(label: str, value: int, limits: tuple[int, int]) -> None:
    low, high = limits
    if not low <= value <= high:
        raise InvalidInputError(f"Valor de {label} fora da faixa {low} a {high}: {value}")
