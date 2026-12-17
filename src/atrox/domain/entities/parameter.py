from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath, PureWindowsPath

from atrox.domain.errors import DomainValidationError

MAX_PARAMETERS = 32
MAX_CHOICES = 32
MAX_CHOICE_LENGTH = 64
MAX_LABEL_LENGTH = 80
MAX_DESCRIPTION_LENGTH = 200
MAX_VALUE_LENGTH = 4_096
TRUE_VALUE = "true"
FALSE_VALUE = "false"
_TRUE_ALIASES = frozenset({TRUE_VALUE, "1", "yes", "sim", "on"})
_FALSE_ALIASES = frozenset({FALSE_VALUE, "0", "no", "nao", "não", "off"})
_NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,31}")
_FLAG_PATTERN = re.compile(r"--[a-z0-9][a-z0-9-]{0,39}")
_INTEGER_PATTERN = re.compile(r"-?[0-9]{1,18}")


class ParameterKind(StrEnum):
    FILE = "file"
    DIRECTORY = "directory"
    TEXT = "text"
    INTEGER = "integer"
    CHOICE = "choice"
    FLAG = "flag"

    @property
    def label(self) -> str:
        return _KIND_LABELS[self]

    @property
    def is_path(self) -> bool:
        return self in {ParameterKind.FILE, ParameterKind.DIRECTORY}


_KIND_LABELS: dict[ParameterKind, str] = {
    ParameterKind.FILE: "arquivo",
    ParameterKind.DIRECTORY: "diretório",
    ParameterKind.TEXT: "texto",
    ParameterKind.INTEGER: "inteiro",
    ParameterKind.CHOICE: "opção",
    ParameterKind.FLAG: "liga/desliga",
}


@dataclass(frozen=True, slots=True)
class ToolParameter:
    name: str
    kind: ParameterKind
    label: str = ""
    flag: str = ""
    required: bool = False
    default: str | None = None
    choices: tuple[str, ...] = ()
    minimum: int | None = None
    maximum: int | None = None
    description: str = ""

    def __post_init__(self) -> None:
        if not _NAME_PATTERN.fullmatch(self.name):
            raise DomainValidationError(
                f"Nome de parâmetro inválido: {self.name!r}; use minúsculas, dígitos e _ (até 32 caracteres)"
            )
        _ensure_display_text(self.label, MAX_LABEL_LENGTH, f"Rótulo do parâmetro {self.name}")
        _ensure_display_text(self.description, MAX_DESCRIPTION_LENGTH, f"Descrição do parâmetro {self.name}")
        if self.flag and not _FLAG_PATTERN.fullmatch(self.flag):
            raise DomainValidationError(
                f"Flag do parâmetro {self.name} inválida: {self.flag!r}; use a forma longa, por exemplo --arquivo"
            )
        self._ensure_kind_rules()
        if self.default is not None:
            self.normalize(self.default)

    @property
    def display_label(self) -> str:
        return self.label or self.name

    @property
    def is_positional(self) -> bool:
        return not self.flag

    @property
    def is_optional_positional(self) -> bool:
        return self.is_positional and not self.required and self.default is None

    def normalize(self, raw: str) -> str:
        if "\x00" in raw or len(raw) > MAX_VALUE_LENGTH:
            raise DomainValidationError(f"Valor inválido para {self.display_label}")
        match self.kind:
            case ParameterKind.FLAG:
                return self._normalize_flag(raw)
            case ParameterKind.INTEGER:
                value = self._normalize_integer(raw)
            case ParameterKind.CHOICE:
                value = self._normalize_choice(raw)
            case ParameterKind.FILE | ParameterKind.DIRECTORY:
                value = self._normalize_path(raw)
            case ParameterKind.TEXT:
                value = raw
        if self.is_positional and value.startswith("-"):
            raise DomainValidationError(
                f"O valor de {self.display_label} não pode começar com '-', porque seria lido como opção"
            )
        return value

    def render(self, value: str) -> tuple[str, ...]:
        if self.kind is ParameterKind.FLAG:
            return (self.flag,) if value == TRUE_VALUE else ()
        if self.is_positional:
            return (value,)
        return (f"{self.flag}={value}",)

    def _ensure_kind_rules(self) -> None:
        if self.kind is ParameterKind.FLAG:
            if not self.flag:
                raise DomainValidationError(f"O parâmetro {self.name} do tipo flag exige o campo flag")
            if self.required:
                raise DomainValidationError(f"O parâmetro {self.name} do tipo flag não pode ser obrigatório")
        if self.kind is ParameterKind.CHOICE:
            self._ensure_choices()
        elif self.choices:
            raise DomainValidationError(f"Somente parâmetros do tipo choice aceitam choices ({self.name})")
        if self.kind is not ParameterKind.INTEGER and (self.minimum is not None or self.maximum is not None):
            raise DomainValidationError(f"Somente parâmetros do tipo integer aceitam minimum e maximum ({self.name})")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise DomainValidationError(f"minimum maior que maximum no parâmetro {self.name}")

    def _ensure_choices(self) -> None:
        if not 1 <= len(self.choices) <= MAX_CHOICES:
            raise DomainValidationError(f"O parâmetro {self.name} precisa de 1 a {MAX_CHOICES} opções")
        if len(set(self.choices)) != len(self.choices):
            raise DomainValidationError(f"Opções repetidas no parâmetro {self.name}")
        for choice in self.choices:
            if not choice or len(choice) > MAX_CHOICE_LENGTH or not choice.isprintable():
                raise DomainValidationError(f"Opção inválida no parâmetro {self.name}")

    def _normalize_flag(self, raw: str) -> str:
        lowered = raw.strip().lower()
        if lowered in _TRUE_ALIASES:
            return TRUE_VALUE
        if lowered in _FALSE_ALIASES:
            return FALSE_VALUE
        raise DomainValidationError(f"{self.display_label} aceita somente true ou false")

    def _normalize_integer(self, raw: str) -> str:
        text = raw.strip()
        if not _INTEGER_PATTERN.fullmatch(text):
            raise DomainValidationError(f"{self.display_label} precisa ser um número inteiro")
        number = int(text)
        if self.minimum is not None and number < self.minimum:
            raise DomainValidationError(f"{self.display_label} precisa ser no mínimo {self.minimum}")
        if self.maximum is not None and number > self.maximum:
            raise DomainValidationError(f"{self.display_label} precisa ser no máximo {self.maximum}")
        return str(number)

    def _normalize_choice(self, raw: str) -> str:
        if raw not in self.choices:
            raise DomainValidationError(f"{self.display_label} aceita somente: {', '.join(self.choices)}")
        return raw

    def _normalize_path(self, raw: str) -> str:
        text = raw.strip()
        if not (PurePosixPath(text).is_absolute() or PureWindowsPath(text).is_absolute()):
            raise DomainValidationError(f"{self.display_label} precisa ser um caminho absoluto")
        return text


def ensure_parameter_set(parameters: Iterable[ToolParameter]) -> tuple[ToolParameter, ...]:
    items = tuple(parameters)
    if len(items) > MAX_PARAMETERS:
        raise DomainValidationError(f"Limite de {MAX_PARAMETERS} parâmetros por ferramenta excedido")
    names = [parameter.name for parameter in items]
    if len(set(names)) != len(names):
        raise DomainValidationError("Nomes de parâmetro repetidos")
    flags = [parameter.flag for parameter in items if parameter.flag]
    if len(set(flags)) != len(flags):
        raise DomainValidationError("Flags de parâmetro repetidas")
    positionals = [parameter for parameter in items if parameter.is_positional]
    if any(parameter.is_optional_positional for parameter in positionals[:-1]):
        raise DomainValidationError("Parâmetro posicional opcional sem valor padrão só pode ser o último posicional")
    return items


def _ensure_display_text(value: str, max_length: int, subject: str) -> None:
    if len(value) > max_length or not value.isprintable():
        raise DomainValidationError(f"{subject} inválido ou acima de {max_length} caracteres")
