from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from atrox.domain.errors import DomainValidationError


@dataclass(frozen=True, slots=True)
class WatchedDirectory:
    path: Path
    enabled: bool = True
    added_at: datetime | None = None
    id: int | None = None

    def __post_init__(self) -> None:
        if not self.path.is_absolute():
            raise DomainValidationError("O diretório monitorado deve ter caminho absoluto")
