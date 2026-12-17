from __future__ import annotations

from enum import StrEnum


class IntegrityStatus(StrEnum):
    VERIFIED = "verified"
    CHANGED = "changed"
    NOT_REVIEWED = "not_reviewed"
    MISSING = "missing"
    NO_ENTRYPOINT = "no_entrypoint"
    UNVERIFIABLE = "unverifiable"

    @property
    def label(self) -> str:
        return _INTEGRITY_LABELS[self]


class ToolState(StrEnum):
    REVIEWED = "reviewed"
    PENDING_REVIEW = "pending_review"
    CHANGED = "changed"
    UNAVAILABLE = "unavailable"
    INCOMPATIBLE = "incompatible"
    DISABLED = "disabled"

    @property
    def label(self) -> str:
        return _STATE_LABELS[self]


_INTEGRITY_LABELS: dict[IntegrityStatus, str] = {
    IntegrityStatus.VERIFIED: "Hash revisado confere",
    IntegrityStatus.CHANGED: "Arquivo de entrada alterado desde a revisão",
    IntegrityStatus.NOT_REVIEWED: "Hash ainda não revisado",
    IntegrityStatus.MISSING: "Arquivo de entrada não encontrado",
    IntegrityStatus.NO_ENTRYPOINT: "Arquivo de entrada não definido",
    IntegrityStatus.UNVERIFIABLE: "Não foi possível calcular o hash do arquivo de entrada",
}

_STATE_LABELS: dict[ToolState, str] = {
    ToolState.REVIEWED: "Revisada",
    ToolState.PENDING_REVIEW: "Revisão pendente",
    ToolState.CHANGED: "Alterada desde a revisão",
    ToolState.UNAVAILABLE: "Indisponível",
    ToolState.INCOMPATIBLE: "Requer ATROX mais recente",
    ToolState.DISABLED: "Desativada",
}
