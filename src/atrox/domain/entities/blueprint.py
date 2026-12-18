from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import PurePosixPath

from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import SemanticVersion, ToolIdentifier

INITIAL_TOOL_VERSION = SemanticVersion(0, 1, 0)
MAX_FOLDER_NAME_LENGTH = 48
MAX_DISPLAY_NAME_LENGTH = 80
MAX_BLUEPRINT_DESCRIPTION_LENGTH = 500

_FOLDER_NAME_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:[-_][a-z0-9]+)*")
_DISPLAY_NAME_PATTERN = re.compile(r"[\w .,:()+/-]+")
_NAME_SEPARATORS = re.compile(r"[-_]")
_FORBIDDEN_SEPARATORS = frozenset({"Zl", "Zp"})
_PLAIN_SPACE = " "


def ensure_folder_name(raw: str) -> str:
    name = raw.strip().lower()
    if len(name) > MAX_FOLDER_NAME_LENGTH or not _FOLDER_NAME_PATTERN.fullmatch(name):
        raise DomainValidationError(
            f"Nome de ferramenta inválido: {raw!r}; use letras minúsculas sem acento, dígitos, '-' ou '_', "
            f"começando por letra, com até {MAX_FOLDER_NAME_LENGTH} caracteres"
        )
    return name


def display_name_from(folder_name: str) -> str:
    return " ".join(part.capitalize() for part in _NAME_SEPARATORS.split(ensure_folder_name(folder_name)))


def ensure_plain_text(raw: str, label: str, max_length: int) -> str:
    text = raw.strip()
    if not text:
        raise DomainValidationError(f"{label}: valor vazio")
    if len(text) > max_length:
        raise DomainValidationError(f"{label}: acima de {max_length} caracteres")
    if any(_is_hidden_or_control(character) for character in text):
        raise DomainValidationError(f"{label}: contém quebra de linha, caractere de controle ou caractere invisível")
    return text


def _is_hidden_or_control(character: str) -> bool:
    category = unicodedata.category(character)
    if category.startswith("C") or category in _FORBIDDEN_SEPARATORS:
        return True
    return category == "Zs" and character != _PLAIN_SPACE


@dataclass(frozen=True, slots=True)
class ToolBlueprint:
    category: str
    folder_name: str
    display_name: str
    description: str
    suggested_profile: str
    minimum_atrox_version: SemanticVersion
    created_on: date
    version: SemanticVersion = INITIAL_TOOL_VERSION

    def __post_init__(self) -> None:
        if ensure_folder_name(self.folder_name) != self.folder_name:
            raise DomainValidationError(f"Nome de ferramenta fora da forma normalizada: {self.folder_name!r}")
        name = ensure_plain_text(self.display_name, "Nome exibido", MAX_DISPLAY_NAME_LENGTH)
        if name != self.display_name or not _DISPLAY_NAME_PATTERN.fullmatch(name):
            raise DomainValidationError(
                f"Nome exibido inválido: {self.display_name!r}; use letras, dígitos, espaço e . , : ( ) + / - _"
            )
        description = ensure_plain_text(self.description, "Descrição", MAX_BLUEPRINT_DESCRIPTION_LENGTH)
        if description != self.description:
            raise DomainValidationError("Descrição com espaços nas extremidades")
        if not self.suggested_profile:
            raise DomainValidationError("O perfil sugerido é obrigatório")
        ToolIdentifier(self._identifier_value())

    @property
    def identifier(self) -> ToolIdentifier:
        return ToolIdentifier(self._identifier_value())

    def _identifier_value(self) -> str:
        return f"{self.category}.{self.folder_name.replace('-', '_')}"


@dataclass(frozen=True, slots=True)
class ScaffoldFile:
    path: PurePosixPath
    content: str

    def __post_init__(self) -> None:
        parts = self.path.parts
        if self.path.is_absolute() or not parts or any(part in {"", ".", ".."} for part in parts):
            raise DomainValidationError(f"Caminho de arquivo gerado inválido: {self.path}")
