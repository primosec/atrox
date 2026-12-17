from __future__ import annotations

import re
from dataclasses import dataclass

from atrox.domain.errors import DomainValidationError

_SUPPORTED_ALGORITHMS: dict[str, int] = {"sha256": 64}
_HEX_PATTERN = re.compile(r"^[0-9a-f]+$")


@dataclass(frozen=True, slots=True)
class ContentHash:
    algorithm: str
    hexdigest: str

    def __post_init__(self) -> None:
        expected_length = _SUPPORTED_ALGORITHMS.get(self.algorithm)
        if expected_length is None:
            raise DomainValidationError(f"Algoritmo de hash não suportado: {self.algorithm}")
        if len(self.hexdigest) != expected_length or not _HEX_PATTERN.fullmatch(self.hexdigest):
            raise DomainValidationError("Hash em formato inválido")

    @classmethod
    def sha256(cls, hexdigest: str) -> ContentHash:
        return cls("sha256", hexdigest.lower())

    @classmethod
    def parse(cls, value: str) -> ContentHash:
        algorithm, separator, digest = value.partition(":")
        if not separator:
            raise DomainValidationError("Hash sem prefixo de algoritmo")
        return cls(algorithm.lower(), digest.lower())

    @property
    def short(self) -> str:
        return self.hexdigest[:12]

    def __str__(self) -> str:
        return f"{self.algorithm}:{self.hexdigest}"
