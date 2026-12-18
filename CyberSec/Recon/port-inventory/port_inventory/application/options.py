from __future__ import annotations

from dataclasses import dataclass

from port_inventory.domain.errors import InvalidOptionError
from port_inventory.domain.services import PortSet

RATE_RANGE = (1, 500)
TIMEOUT_MS_RANGE = (100, 2_000)
PUBLIC_MAX_RATE = 20
MAX_PROBES = 30_000
MAX_WORKERS = 128
BUDGET_SECONDS = 270.0


@dataclass(frozen=True, slots=True)
class InventoryOptions:
    port_set: PortSet = PortSet.COMMON
    ports: tuple[int, ...] = ()
    rate: int = 100
    timeout_ms: int = 1_000
    banner: bool = False
    authorized_public: bool = False
    budget: float = BUDGET_SECONDS

    def __post_init__(self) -> None:
        _check("taxa de conexões por segundo", self.rate, RATE_RANGE)
        _check("tempo máximo por conexão (ms)", self.timeout_ms, TIMEOUT_MS_RANGE)
        if not 0 < self.budget <= BUDGET_SECONDS:
            raise InvalidOptionError(f"O orçamento de tempo precisa ficar entre 0 e {BUDGET_SECONDS:g} s")

    @property
    def timeout(self) -> float:
        return self.timeout_ms / 1_000


def _check(label: str, value: int, limits: tuple[int, int]) -> None:
    low, high = limits
    if not low <= value <= high:
        raise InvalidOptionError(f"Valor de {label} fora da faixa {low} a {high}: {value}")
