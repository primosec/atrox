from __future__ import annotations

from dataclasses import dataclass

from tech_fingerprint.domain.errors import InvalidOptionError

KIB = 1_024
TIMEOUT_RANGE = (1.0, 60.0)
MAX_BYTES_RANGE = (16 * KIB, 4_096 * KIB)
MAX_REDIRECTS_RANGE = (0, 5)


@dataclass(frozen=True, slots=True)
class FingerprintOptions:
    timeout: float = 10.0
    max_bytes: int = 512 * KIB
    max_redirects: int = 3
    verify_tls: bool = True

    def __post_init__(self) -> None:
        _check("tempo máximo", self.timeout, TIMEOUT_RANGE, "s")
        _check(
            "tamanho máximo do corpo",
            self.max_bytes // KIB,
            (MAX_BYTES_RANGE[0] // KIB, MAX_BYTES_RANGE[1] // KIB),
            " KiB",
        )
        if self.max_bytes % KIB:
            raise InvalidOptionError("O tamanho máximo do corpo deve ser múltiplo de 1 KiB")
        _check("redirecionamentos", self.max_redirects, MAX_REDIRECTS_RANGE, "")

    @property
    def max_kib(self) -> int:
        return self.max_bytes // KIB


def _check(label: str, value: float, limits: tuple[float, float], unit: str) -> None:
    low, high = limits
    if not low <= value <= high:
        raise InvalidOptionError(f"Valor de {label} fora da faixa {low:g} a {high:g}{unit}: {value:g}{unit}")
