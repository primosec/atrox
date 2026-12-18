from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import ExecutionStatus, IsolationLevel, ResultStatus

_SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
MIN_TIMEOUT_SECONDS = 1
MAX_TIMEOUT_SECONDS = 86_400
MIN_OUTPUT_BYTES = 1_024
MAX_OUTPUT_BYTES = 256 * 1_024 * 1_024
MAX_RESULT_FIELDS = 50
MAX_RESULT_FIELD_NAME_LENGTH = 64
MAX_RESULT_FIELD_VALUE_LENGTH = 2_000


@dataclass(frozen=True, slots=True)
class ExecutionProfile:
    slug: str
    name: str
    isolation: IsolationLevel
    description: str = ""
    allowed_interpreters: frozenset[str] = field(default_factory=frozenset)
    network_allowed: bool = False
    timeout_seconds: int = 300
    max_output_bytes: int = 1_048_576
    enabled: bool = True
    id: int | None = None

    def __post_init__(self) -> None:
        if not _SLUG_PATTERN.fullmatch(self.slug):
            raise DomainValidationError(f"Identificador de perfil inválido: {self.slug!r}")
        if not MIN_TIMEOUT_SECONDS <= self.timeout_seconds <= MAX_TIMEOUT_SECONDS:
            raise DomainValidationError("Timeout do perfil fora dos limites permitidos")
        if not MIN_OUTPUT_BYTES <= self.max_output_bytes <= MAX_OUTPUT_BYTES:
            raise DomainValidationError("Limite de saída do perfil fora dos limites permitidos")

    @property
    def permits_execution(self) -> bool:
        return self.enabled and self.isolation is not IsolationLevel.NONE

    @property
    def runs_on_host(self) -> bool:
        return self.isolation is IsolationLevel.HOST


@dataclass(frozen=True, slots=True)
class ResultField:
    name: str
    value: str

    def __post_init__(self) -> None:
        if not self.name or len(self.name) > MAX_RESULT_FIELD_NAME_LENGTH:
            raise DomainValidationError("Nome de campo do resultado inválido")
        if len(self.value) > MAX_RESULT_FIELD_VALUE_LENGTH:
            raise DomainValidationError("Valor de campo do resultado excede o limite permitido")


@dataclass(frozen=True, slots=True)
class ExecutionRecord:
    tool_id: int
    profile_id: int
    status: ExecutionStatus
    started_at: datetime
    command_summary: str = ""
    finished_at: datetime | None = None
    exit_code: int | None = None
    log_path: Path | None = None
    environment_id: int | None = None
    result_status: ResultStatus = ResultStatus.NOT_DECLARED
    result_fields: tuple[ResultField, ...] = ()
    result_truncated: bool = False
    id: int | None = None

    def __post_init__(self) -> None:
        if self.result_fields and self.result_status is not ResultStatus.CAPTURED:
            raise DomainValidationError("Campos de resultado exigem resultado capturado")
        if len(self.result_fields) > MAX_RESULT_FIELDS:
            raise DomainValidationError("Quantidade de campos do resultado excede o limite permitido")

    @property
    def duration_seconds(self) -> float | None:
        if self.finished_at is None:
            return None
        return (self.finished_at - self.started_at).total_seconds()
