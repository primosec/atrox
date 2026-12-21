from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class SkipReason(Enum):
    SYMLINK = "symlink"
    SPECIAL = "special"
    DEPTH = "depth"
    FILE_LIMIT = "file_limit"
    ENTRY_LIMIT = "entry_limit"
    TOTAL_LIMIT = "total_limit"
    UNREADABLE = "unreadable"
    TOO_LARGE = "too_large"
    INVALID_JSON = "invalid_json"
    TOO_DEEP = "too_deep"
    NOT_OBJECT = "not_object"
    PLAN_ONLY = "plan_only"
    NO_TOOL = "no_tool"
    UNKNOWN_TOOL = "unknown_tool"
    UNSUPPORTED_SCHEMA = "unsupported_schema"
    NO_STATUS = "no_status"
    DUPLICATE = "duplicate"
    BUDGET = "budget"
    INTERRUPTED = "interrupted"

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    SkipReason.SYMLINK: "link simbólico, não seguido",
    SkipReason.SPECIAL: "não é arquivo comum",
    SkipReason.DEPTH: "abaixo da profundidade máxima de pastas",
    SkipReason.FILE_LIMIT: "acima do limite de arquivos",
    SkipReason.ENTRY_LIMIT: "acima do limite de itens percorridos",
    SkipReason.TOTAL_LIMIT: "acima do limite total de bytes lidos",
    SkipReason.UNREADABLE: "não pôde ser lido",
    SkipReason.TOO_LARGE: "maior que o limite por arquivo",
    SkipReason.INVALID_JSON: "JSON inválido",
    SkipReason.TOO_DEEP: "JSON com aninhamento excessivo",
    SkipReason.NOT_OBJECT: "JSON que não é um objeto",
    SkipReason.PLAN_ONLY: "JSON só de plano (--plan), sem resultado",
    SkipReason.NO_TOOL: "sem identificação da ferramenta (tool.id)",
    SkipReason.UNKNOWN_TOOL: "ferramenta não suportada",
    SkipReason.UNSUPPORTED_SCHEMA: "versão de esquema não suportada",
    SkipReason.NO_STATUS: "resultado sem situação (status)",
    SkipReason.DUPLICATE: "conteúdo idêntico a outro arquivo já lido",
    SkipReason.BUDGET: "tempo máximo atingido antes da leitura",
    SkipReason.INTERRUPTED: "interrompido antes da leitura",
}


@dataclass(frozen=True, slots=True)
class SkippedFile:
    display: str
    reason: SkipReason
    detail: str = ""


@dataclass(frozen=True, slots=True)
class SourceFile:
    index: int
    display: str
    tool_id: str
    tool_name: str
    tool_version: str
    schema_version: int
    status: str
    target: str
    collected_at: datetime | None
    stale: bool
    size: int
    sha256: str

    @property
    def label(self) -> str:
        return f"F{self.index}"
