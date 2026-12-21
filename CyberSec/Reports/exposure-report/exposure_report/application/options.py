from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from exposure_report.domain.errors import InvalidInputError
from exposure_report.domain.report import ReportLimits
from exposure_report.domain.severity import Severity

DEFAULT_TITLE = "Relatório de superfície de exposição"
MAX_TITLE_LENGTH = 120
MAX_FILES_RANGE = (1, 500)
MAX_DEPTH_RANGE = (0, 10)
MAX_AGE_RANGE = (1, 3650)
DEFAULT_MAX_FILES = 200
DEFAULT_MAX_DEPTH = 3
DEFAULT_MAX_AGE_DAYS = 30
MAX_FILE_BYTES = 8 * 1_024 * 1_024
MAX_TOTAL_BYTES = 256 * 1_024 * 1_024
MAX_ENTRIES = 20_000
MAX_JSON_DEPTH = 64
MAX_ASSETS = 5_000
MAX_FINDINGS = 2_000
MAX_REPORT_BYTES = 4 * 1_024 * 1_024
BUDGET_SECONDS = 240.0


@dataclass(frozen=True, slots=True)
class ReportOptions:
    input_dir: Path
    output_dir: Path | None = None
    title: str = DEFAULT_TITLE
    min_severity: Severity = Severity.INFO
    max_age_days: int = DEFAULT_MAX_AGE_DAYS
    max_files: int = DEFAULT_MAX_FILES
    max_depth: int = DEFAULT_MAX_DEPTH

    def __post_init__(self) -> None:
        _check("máximo de arquivos", self.max_files, MAX_FILES_RANGE)
        _check("profundidade de pastas", self.max_depth, MAX_DEPTH_RANGE)
        _check("idade máxima em dias", self.max_age_days, MAX_AGE_RANGE)
        _check_title(self.title)

    def limits(self) -> ReportLimits:
        return ReportLimits(
            max_files=self.max_files,
            max_depth=self.max_depth,
            max_file_bytes=MAX_FILE_BYTES,
            max_total_bytes=MAX_TOTAL_BYTES,
            max_entries=MAX_ENTRIES,
            max_json_depth=MAX_JSON_DEPTH,
            max_assets=MAX_ASSETS,
            max_findings=MAX_FINDINGS,
            max_report_bytes=MAX_REPORT_BYTES,
            budget_seconds=BUDGET_SECONDS,
        )


def _check(label: str, value: int, limits: tuple[int, int]) -> None:
    low, high = limits
    if not low <= value <= high:
        raise InvalidInputError(f"Valor de {label} fora da faixa {low} a {high}: {value}")


def _check_title(title: str) -> None:
    if not title.strip():
        raise InvalidInputError("O título do relatório não pode ficar vazio")
    if len(title) > MAX_TITLE_LENGTH:
        raise InvalidInputError(f"O título do relatório passa de {MAX_TITLE_LENGTH} caracteres")
    if not title.isprintable():
        raise InvalidInputError("O título do relatório não aceita quebras de linha nem caracteres de controle")
