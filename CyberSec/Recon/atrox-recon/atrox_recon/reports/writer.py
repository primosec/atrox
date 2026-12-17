from __future__ import annotations

import os
import re
import secrets
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from atrox_recon.domain.errors import ConfigurationError
from atrox_recon.domain.result import ReconResult
from atrox_recon.reports.formats import ReportFormat
from atrox_recon.reports.html_report import render_html
from atrox_recon.reports.json_report import render_json
from atrox_recon.reports.text_report import render_text

APPLICATION_DIRECTORY = "atrox-recon"
REPORTS_DIRECTORY = "reports"
PRIVATE_DIRECTORY_MODE = 0o700
PRIVATE_FILE_MODE = 0o600
MAX_STEM_TARGET_LENGTH = 80
UNIQUE_SUFFIX_BYTES = 3
FALLBACK_STEM = "alvo"
_UNSAFE_CHARACTERS = re.compile(r"[^a-z0-9.-]+")
RENDERERS: dict[ReportFormat, Callable[[ReconResult], str]] = {
    ReportFormat.JSON: render_json,
    ReportFormat.TXT: render_text,
    ReportFormat.HTML: render_html,
}


def default_report_directory(environment: Mapping[str, str], home: Path, platform_name: str = os.name) -> Path:
    if platform_name == "nt":
        local = environment.get("LOCALAPPDATA", "")
        base = Path(local) if local and Path(local).is_absolute() else home / "AppData" / "Local"
    else:
        data_home = environment.get("XDG_DATA_HOME", "")
        base = Path(data_home) if data_home and Path(data_home).is_absolute() else home / ".local" / "share"
    return base / APPLICATION_DIRECTORY / REPORTS_DIRECTORY


def report_stem(result: ReconResult, suffix: str) -> str:
    target = _UNSAFE_CHARACTERS.sub("-", result.target.value.lower()).strip("-.")[:MAX_STEM_TARGET_LENGTH]
    return f"recon-{target or FALLBACK_STEM}-{result.finished_at:%Y%m%dT%H%M%SZ}-{suffix}"


class ReportWriter:
    def __init__(self, directory: Path, unique_suffix: Callable[[], str] | None = None) -> None:
        self._directory = directory
        self._unique_suffix = unique_suffix or (lambda: secrets.token_hex(UNIQUE_SUFFIX_BYTES))

    @property
    def directory(self) -> Path:
        return self._directory

    def write(self, result: ReconResult, formats: Iterable[ReportFormat]) -> tuple[Path, ...]:
        self._prepare_directory()
        stem = report_stem(result, self._unique_suffix())
        paths: list[Path] = []
        for report_format in dict.fromkeys(formats):
            path = self._directory / f"{stem}.{report_format.extension}"
            _write_private(path, RENDERERS[report_format](result))
            paths.append(path)
        return tuple(paths)

    def _prepare_directory(self) -> None:
        if self._directory.is_symlink():
            raise ConfigurationError(f"O diretório de relatórios não pode ser um link simbólico: {self._directory}")
        existed = self._directory.exists()
        self._directory.mkdir(mode=PRIVATE_DIRECTORY_MODE, parents=True, exist_ok=True)
        if not self._directory.is_dir():
            raise ConfigurationError(f"O caminho de relatórios não é um diretório: {self._directory}")
        if not existed and os.name == "posix":
            self._directory.chmod(PRIVATE_DIRECTORY_MODE)


def _write_private(path: Path, content: str) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, PRIVATE_FILE_MODE)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
