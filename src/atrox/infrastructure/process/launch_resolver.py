from __future__ import annotations

import os
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from atrox.domain.ports import EnvironmentProvider, LaunchTarget
from atrox.domain.value_objects import Language
from atrox.infrastructure.process.environment import MinimalEnvironmentProvider

POWERSHELL_PREFIX: tuple[str, ...] = ("-NoProfile", "-NonInteractive", "-File")


@dataclass(frozen=True, slots=True)
class InterpreterChoice:
    programs: tuple[str, ...]
    prefix_arguments: tuple[str, ...] = ()


_PYTHON_PROGRAMS_BY_PLATFORM: dict[str, tuple[str, ...]] = {
    "posix": ("python3", "python"),
    "nt": ("python", "python3"),
}

_STATIC_CHOICES: dict[Language, InterpreterChoice] = {
    Language.SHELL: InterpreterChoice(("bash", "sh")),
    Language.POWERSHELL: InterpreterChoice(("pwsh", "powershell"), POWERSHELL_PREFIX),
    Language.JAVASCRIPT: InterpreterChoice(("node",)),
    Language.RUBY: InterpreterChoice(("ruby",)),
}

_JAVA_CHOICES_BY_SUFFIX: dict[str, InterpreterChoice] = {
    ".jar": InterpreterChoice(("java",), ("-jar",)),
    ".java": InterpreterChoice(("java",)),
}

KNOWN_INTERPRETERS: tuple[str, ...] = ("python3", "python", "bash", "sh", "pwsh", "powershell", "node", "ruby", "java")


class SystemLaunchResolver:
    def __init__(self, environment: EnvironmentProvider | None = None, platform_name: str = os.name) -> None:
        self._environment = environment or MinimalEnvironmentProvider()
        self._platform_name = platform_name

    def resolve(self, language: Language, entrypoint: Path, tool_root: Path | None = None) -> LaunchTarget | None:
        if language is Language.BINARY:
            return self._native_target(entrypoint)
        choice = self._choice_for(language, entrypoint)
        if choice is None:
            return None
        executable = self._locate_first(choice.programs, forbidden_tree=tool_root or entrypoint.parent)
        if executable is None:
            return None
        return LaunchTarget(executable, choice.prefix_arguments)

    def available_interpreters(self) -> Mapping[str, Path]:
        found: dict[str, Path] = {}
        for program in KNOWN_INTERPRETERS:
            located = self._locate(program, forbidden_tree=None)
            if located is not None:
                found[program] = located
        return found

    def _choice_for(self, language: Language, entrypoint: Path) -> InterpreterChoice | None:
        if language is Language.PYTHON:
            return InterpreterChoice(_PYTHON_PROGRAMS_BY_PLATFORM.get(self._platform_name, ("python3", "python")))
        if language is Language.JAVA:
            return _JAVA_CHOICES_BY_SUFFIX.get(entrypoint.suffix.lower())
        return _STATIC_CHOICES.get(language)

    def _native_target(self, entrypoint: Path) -> LaunchTarget | None:
        if not entrypoint.is_absolute() or not entrypoint.is_file():
            return None
        if self._platform_name == "nt":
            return LaunchTarget(entrypoint) if entrypoint.suffix.lower() == ".exe" else None
        return LaunchTarget(entrypoint) if os.access(entrypoint, os.X_OK) else None

    def _locate_first(self, programs: tuple[str, ...], forbidden_tree: Path) -> Path | None:
        for program in programs:
            located = self._locate(program, forbidden_tree)
            if located is not None:
                return located
        return None

    def _locate(self, program: str, forbidden_tree: Path | None) -> Path | None:
        search_path = self._search_path(forbidden_tree)
        if not search_path:
            return None
        found = shutil.which(program, path=search_path)
        if found is None:
            return None
        candidate = Path(found)
        if not candidate.is_absolute() or _is_inside(candidate, forbidden_tree):
            return None
        return candidate

    def _search_path(self, forbidden_tree: Path | None) -> str:
        environment = self._environment.minimal_environment()
        raw_path = next((value for name, value in environment.items() if name.upper() == "PATH"), "")
        entries = [entry for entry in raw_path.split(os.pathsep) if _is_trusted_directory(entry, forbidden_tree)]
        return os.pathsep.join(entries)


def _is_trusted_directory(entry: str, forbidden_tree: Path | None) -> bool:
    if not entry or not Path(entry).is_absolute():
        return False
    return not _is_inside(Path(entry), forbidden_tree)


def _is_inside(candidate: Path, forbidden_tree: Path | None) -> bool:
    if forbidden_tree is None:
        return False
    tree = forbidden_tree.resolve()
    variants = (candidate.absolute(), candidate.resolve())
    return any(variant == tree or tree in variant.parents for variant in variants)
