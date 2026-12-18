from __future__ import annotations

from dataclasses import dataclass

from asn_explorer.domain.errors import InvalidOptionError

TIMEOUT_RANGE = (1, 45)
MAX_PREFIXES_RANGE = (0, 10_000)
MAX_NEIGHBOURS_RANGE = (0, 1_000)


@dataclass(frozen=True, slots=True)
class ExplorerOptions:
    timeout: float = 20.0
    max_prefixes: int = 30
    max_neighbours: int = 15
    include_routing: bool = True

    def __post_init__(self) -> None:
        _check("tempo máximo por consulta", self.timeout, TIMEOUT_RANGE, " s")
        _check("prefixos listados", self.max_prefixes, MAX_PREFIXES_RANGE, "")
        _check("vizinhos listados", self.max_neighbours, MAX_NEIGHBOURS_RANGE, "")


def _check(label: str, value: float, limits: tuple[int, int], unit: str) -> None:
    low, high = limits
    if not low <= value <= high:
        raise InvalidOptionError(f"Valor de {label} fora da faixa {low} a {high}{unit}: {value:g}{unit}")
