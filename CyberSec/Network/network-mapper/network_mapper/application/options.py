from __future__ import annotations

from dataclasses import dataclass

from network_mapper.domain.errors import InvalidOptionError

RATE_RANGE = (1, 500)
TIMEOUT_MS_RANGE = (100, 2_000)
DEFAULT_RATE = 100
DEFAULT_TIMEOUT_MS = 1_000
MAX_WORKERS = 128
BUDGET_SECONDS = 270.0
NAMES_SECONDS = 10.0
MAX_NAMES = 256


@dataclass(frozen=True, slots=True)
class MapOptions:
    rate: int = DEFAULT_RATE
    timeout_ms: int = DEFAULT_TIMEOUT_MS
    names: bool = False
    budget: float = BUDGET_SECONDS

    def __post_init__(self) -> None:
        _check("taxa de conexões por segundo", self.rate, RATE_RANGE)
        _check("espera por conexão (ms)", self.timeout_ms, TIMEOUT_MS_RANGE)
        if not NAMES_SECONDS < self.budget <= BUDGET_SECONDS:
            raise InvalidOptionError(
                f"O orçamento de tempo precisa ficar acima de {NAMES_SECONDS:g} s e até {BUDGET_SECONDS:g} s"
            )

    @property
    def timeout(self) -> float:
        return self.timeout_ms / 1_000

    @property
    def sweep_budget(self) -> float:
        return self.budget - NAMES_SECONDS if self.names else self.budget


def _check(label: str, value: int, limits: tuple[int, int]) -> None:
    low, high = limits
    if not low <= value <= high:
        raise InvalidOptionError(f"Valor de {label} fora da faixa {low} a {high}: {value}")
