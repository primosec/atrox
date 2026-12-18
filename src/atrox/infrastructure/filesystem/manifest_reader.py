from __future__ import annotations

import tomllib
from collections.abc import Mapping
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from atrox.domain.entities import ToolManifest
from atrox.domain.errors import PathOutsideRootError
from atrox.domain.services import ensure_within
from atrox.infrastructure.filesystem.manifest_parameters import parse_parameters, printable_label
from atrox.infrastructure.filesystem.safe_file import read_regular_file

MAX_MANIFEST_BYTES = 64 * 1_024
MAX_TEXT_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 4_000
MAX_TAGS = 32
MAX_TAG_LENGTH = 40
MAX_WARNINGS = 20

TOOL_SECTION = "tool"
EXECUTION_SECTION = "execution"
COMPATIBILITY_SECTION = "compatibility"
PARAMETERS_SECTION = "parameters"
OUTPUT_SECTION = "output"
KNOWN_KEYS: Mapping[str, frozenset[str]] = {
    TOOL_SECTION: frozenset({"id", "name", "version", "description", "category", "language", "entrypoint", "tags"}),
    EXECUTION_SECTION: frozenset({"profile", "requires_confirmation"}),
    COMPATIBILITY_SECTION: frozenset({"minimum_atrox_version"}),
    OUTPUT_SECTION: frozenset({"format"}),
}


class InvalidManifestError(ValueError):
    pass


class _Table:
    def __init__(self, document: Mapping[str, Any], key: str) -> None:
        value = document.get(key, {})
        if not isinstance(value, dict):
            raise InvalidManifestError(key)
        self._values: dict[str, Any] = value

    @property
    def keys(self) -> frozenset[str]:
        return frozenset(self._values)

    def text(self, key: str, max_length: int = MAX_TEXT_LENGTH) -> str:
        value = self._values.get(key, "")
        if not isinstance(value, str) or len(value) > max_length or "\x00" in value:
            raise InvalidManifestError(key)
        return value.strip()

    def flag(self, key: str, default: bool) -> bool:
        value = self._values.get(key, default)
        if not isinstance(value, bool):
            raise InvalidManifestError(key)
        return value

    def text_list(self, key: str) -> tuple[str, ...]:
        value = self._values.get(key, [])
        if not isinstance(value, list) or len(value) > MAX_TAGS:
            raise InvalidManifestError(key)
        if not all(isinstance(item, str) and len(item) <= MAX_TAG_LENGTH for item in value):
            raise InvalidManifestError(key)
        return tuple(item.strip() for item in value)


class ManifestReader:
    def read(self, manifest_path: Path) -> ToolManifest | None:
        try:
            return self._parse(manifest_path)
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError, InvalidManifestError, PathOutsideRootError):
            return None

    def _parse(self, manifest_path: Path) -> ToolManifest:
        content = read_regular_file(manifest_path, MAX_MANIFEST_BYTES)
        if content is None:
            raise InvalidManifestError("size")
        document = tomllib.loads(content.decode("utf-8"))
        tables = {section: _Table(document, section) for section in KNOWN_KEYS}
        tool = tables[TOOL_SECTION]
        execution = tables[EXECUTION_SECTION]
        requires_confirmation = execution.flag("requires_confirmation", default=True)
        parameters, parameter_warnings = parse_parameters(document.get(PARAMETERS_SECTION))
        warnings = [*_structure_warnings(document, tables, requires_confirmation), *parameter_warnings]
        return ToolManifest(
            tool_id=tool.text("id"),
            name=tool.text("name"),
            description=tool.text("description", MAX_DESCRIPTION_LENGTH),
            version=tool.text("version"),
            category=tool.text("category"),
            language=tool.text("language"),
            entrypoint=self._validated_entrypoint(tool.text("entrypoint"), manifest_path.parent),
            tags=tool.text_list("tags"),
            profile=execution.text("profile"),
            requires_confirmation=requires_confirmation,
            minimum_atrox_version=tables[COMPATIBILITY_SECTION].text("minimum_atrox_version"),
            parameters=parameters,
            output_format=tables[OUTPUT_SECTION].text("format"),
            warnings=tuple(warnings[:MAX_WARNINGS]),
        )

    @staticmethod
    def _validated_entrypoint(entrypoint: str, tool_directory: Path) -> str:
        if not entrypoint:
            return ""
        if not is_safe_relative_path(entrypoint):
            raise InvalidManifestError("entrypoint")
        ensure_within(tool_directory / entrypoint, tool_directory)
        return PureWindowsPath(entrypoint).as_posix()


def _structure_warnings(
    document: Mapping[str, Any], tables: Mapping[str, _Table], requires_confirmation: bool
) -> list[str]:
    warnings = [
        f"Seção [{printable_label(section)}] desconhecida no manifesto; ignorada"
        for section in sorted(document)
        if section not in KNOWN_KEYS and section != PARAMETERS_SECTION
    ]
    for section, table in tables.items():
        warnings.extend(
            f"Campo {section}.{printable_label(key)} desconhecido no manifesto; ignorado"
            for key in sorted(table.keys - KNOWN_KEYS[section])
        )
    if not requires_confirmation:
        warnings.append("execution.requires_confirmation = false é ignorado; a confirmação é sempre obrigatória")
    return warnings


def is_safe_relative_path(value: str) -> bool:
    windows_view = PureWindowsPath(value)
    posix_view = PurePosixPath(value)
    if windows_view.anchor or posix_view.is_absolute():
        return False
    return ".." not in windows_view.parts and ".." not in posix_view.parts
