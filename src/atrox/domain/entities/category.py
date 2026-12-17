from __future__ import annotations

import re
from dataclasses import dataclass

from atrox.domain.errors import DomainValidationError

_SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


@dataclass(frozen=True, slots=True)
class Category:
    slug: str
    name: str
    description: str = ""
    id: int | None = None

    def __post_init__(self) -> None:
        if not _SLUG_PATTERN.fullmatch(self.slug):
            raise DomainValidationError(f"Identificador de categoria inválido: {self.slug!r}")
        if not self.name.strip():
            raise DomainValidationError("O nome da categoria é obrigatório")
