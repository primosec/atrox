from __future__ import annotations

from enum import StrEnum

RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_RESULT_BYTES = 64 * 1_024


class OutputFormat(StrEnum):
    JSON = "json"


class ResultStatus(StrEnum):
    NOT_DECLARED = "none"
    CAPTURED = "captured"
    EMPTY = "empty"
    INVALID = "invalid"
    TOO_LARGE = "too_large"
    UNREADABLE = "unreadable"

    @property
    def label(self) -> str:
        return _RESULT_LABELS[self]


_RESULT_LABELS: dict[ResultStatus, str] = {
    ResultStatus.NOT_DECLARED: "A ferramenta não declara resultado estruturado",
    ResultStatus.CAPTURED: "Resultado capturado",
    ResultStatus.EMPTY: "A ferramenta não gravou resultado",
    ResultStatus.INVALID: "Resultado descartado: não é um objeto JSON válido em UTF-8",
    ResultStatus.TOO_LARGE: "Resultado descartado: excede 64 KiB",
    ResultStatus.UNREADABLE: "Resultado descartado: arquivo substituído, removido ou ilegível",
}
