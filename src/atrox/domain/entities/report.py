from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import ContentHash

MAX_TITLE_LENGTH = 200


@dataclass(frozen=True, slots=True)
class ReportReference:
    title: str
    path: Path
    created_at: datetime
    content_hash: ContentHash | None = None
    tool_id: int | None = None
    execution_id: int | None = None
    scope: str = ""
    environment: str = ""
    id: int | None = None

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise DomainValidationError("O título do relatório é obrigatório")
        if len(self.title) > MAX_TITLE_LENGTH:
            raise DomainValidationError("Título do relatório excede o limite permitido")
