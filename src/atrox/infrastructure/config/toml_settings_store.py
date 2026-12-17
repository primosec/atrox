from __future__ import annotations

import tomllib
from pathlib import Path

import tomli_w

from atrox.application.settings import AppSettings
from atrox.domain.errors import ConfigurationError
from atrox.infrastructure.config.settings_codec import settings_from_document, settings_to_document
from atrox.infrastructure.platform.files import write_private_text


class TomlSettingsStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> AppSettings:
        if not self._path.exists():
            return AppSettings()
        return settings_from_document(self._read_document())

    def save(self, settings: AppSettings) -> None:
        write_private_text(self._path, tomli_w.dumps(settings_to_document(settings)))

    def _read_document(self) -> dict[str, object]:
        try:
            text = self._path.read_text(encoding="utf-8")
        except UnicodeDecodeError as error:
            raise ConfigurationError(f"O arquivo de configuração não está em UTF-8: {self._path}") from error
        except OSError as error:
            raise ConfigurationError(f"Não foi possível ler o arquivo de configuração: {self._path}") from error
        try:
            return tomllib.loads(text)
        except tomllib.TOMLDecodeError as error:
            raise ConfigurationError(f"Arquivo de configuração inválido ({self._path.name}): {error}") from error
