from __future__ import annotations

import re
from dataclasses import dataclass

from atrox.domain.errors import DomainValidationError

_IDENTIFIER_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,31}\.[a-z0-9][a-z0-9_]{0,63}")


@dataclass(frozen=True, slots=True)
class ToolIdentifier:
    value: str

    def __post_init__(self) -> None:
        if not _IDENTIFIER_PATTERN.fullmatch(self.value):
            raise DomainValidationError(
                f"Identificador de ferramenta inválido: {self.value!r}; use categoria.nome em minúsculas"
            )

    @property
    def namespace(self) -> str:
        return self.value.partition(".")[0]

    def __str__(self) -> str:
        return self.value
