from __future__ import annotations

from dataclasses import dataclass

from metadata_extractor.domain.errors import InvalidOptionError
from metadata_extractor.domain.report import PlanLimits

MAX_FILES_RANGE = (1, 500)
MAX_DEPTH_RANGE = (0, 20)
MAX_SIZE_MIB_RANGE = (1, 256)
DEFAULT_MAX_FILES = 100
DEFAULT_MAX_DEPTH = 5
DEFAULT_MAX_SIZE_MIB = 64
MAX_TOTAL_BYTES = 1_024 * 1_024 * 1_024
MAX_ENTRIES = 20_000
BUDGET_SECONDS = 270.0
MEBIBYTE = 1_024 * 1_024


@dataclass(frozen=True, slots=True)
class ExtractionOptions:
    max_files: int = DEFAULT_MAX_FILES
    max_depth: int = DEFAULT_MAX_DEPTH
    max_size_mib: int = DEFAULT_MAX_SIZE_MIB
    budget_seconds: float = BUDGET_SECONDS

    def __post_init__(self) -> None:
        _check("limite de arquivos", self.max_files, MAX_FILES_RANGE)
        _check("profundidade máxima", self.max_depth, MAX_DEPTH_RANGE)
        _check("tamanho máximo por arquivo (MiB)", self.max_size_mib, MAX_SIZE_MIB_RANGE)
        if not 0 < self.budget_seconds <= BUDGET_SECONDS:
            raise InvalidOptionError(f"O orçamento de tempo precisa ficar entre 0 e {BUDGET_SECONDS:g} s")

    @property
    def limits(self) -> PlanLimits:
        return PlanLimits(
            max_files=self.max_files,
            max_depth=self.max_depth,
            max_size_bytes=self.max_size_mib * MEBIBYTE,
            max_total_bytes=MAX_TOTAL_BYTES,
            max_entries=MAX_ENTRIES,
            budget_seconds=self.budget_seconds,
        )


def _check(label: str, value: int, limits: tuple[int, int]) -> None:
    low, high = limits
    if not low <= value <= high:
        raise InvalidOptionError(f"Valor de {label} fora da faixa {low} a {high}: {value}")
