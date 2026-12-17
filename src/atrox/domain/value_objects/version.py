from __future__ import annotations

import re
from dataclasses import dataclass

from atrox.domain.errors import DomainValidationError

_VERSION_PATTERN = re.compile(r"(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})")


@dataclass(frozen=True, slots=True, order=True)
class SemanticVersion:
    major: int
    minor: int
    patch: int

    def __post_init__(self) -> None:
        if min(self.major, self.minor, self.patch) < 0:
            raise DomainValidationError("Versão com componente negativo")

    @classmethod
    def parse(cls, value: str) -> SemanticVersion:
        match = _VERSION_PATTERN.fullmatch(value.strip())
        if match is None:
            raise DomainValidationError(f"Versão inválida: {value!r}; use o formato MAIOR.MENOR.CORREÇÃO")
        major, minor, patch = (int(part) for part in match.groups())
        return cls(major, minor, patch)

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"
