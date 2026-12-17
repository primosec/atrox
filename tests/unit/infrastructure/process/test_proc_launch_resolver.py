from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

import pytest

from atrox.domain.value_objects import Language
from atrox.infrastructure.process.launch_resolver import POWERSHELL_PREFIX, SystemLaunchResolver

pytestmark = [pytest.mark.unit, pytest.mark.skipif(os.name != "posix", reason="usa executáveis POSIX falsos")]


class StaticEnvironment:
    def __init__(self, *directories: Path | str) -> None:
        self._path = os.pathsep.join(str(directory) for directory in directories)

    def minimal_environment(self) -> Mapping[str, str]:
        return {"PATH": self._path}


def _fake_program(directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    program = directory / name
    program.write_text("#!/bin/sh\nexit 0\n")
    program.chmod(0o755)
    return program


@pytest.fixture
def system_bin(tmp_path: Path) -> Path:
    return tmp_path / "system" / "bin"


@pytest.fixture
def tool_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "tools" / "evil"
    directory.mkdir(parents=True)
    return directory


def test_resolves_python_from_trusted_path(system_bin: Path, tool_dir: Path) -> None:
    interpreter = _fake_program(system_bin, "python3")
    resolver = SystemLaunchResolver(StaticEnvironment(system_bin), "posix")

    target = resolver.resolve(Language.PYTHON, tool_dir / "main.py")

    assert target is not None
    assert target.executable == interpreter
    assert target.executable.is_absolute()
    assert target.prefix_arguments == ()
    assert target.interpreter_name == "python3"


def test_never_returns_interpreter_inside_tool_directory(system_bin: Path, tool_dir: Path) -> None:
    _fake_program(tool_dir / "bin", "python3")
    trusted = _fake_program(system_bin, "python3")
    resolver = SystemLaunchResolver(StaticEnvironment(tool_dir / "bin", system_bin), "posix")

    target = resolver.resolve(Language.PYTHON, tool_dir / "main.py")

    assert target is not None
    assert target.executable == trusted


def test_never_returns_interpreter_planted_at_tool_root_for_nested_entrypoint(system_bin: Path, tool_dir: Path) -> None:
    _fake_program(tool_dir / ".venv" / "bin", "python3")
    trusted = _fake_program(system_bin, "python3")
    resolver = SystemLaunchResolver(StaticEnvironment(tool_dir / ".venv" / "bin", system_bin), "posix")

    target = resolver.resolve(Language.PYTHON, tool_dir / "src" / "main.py", tool_root=tool_dir)

    assert target is not None
    assert target.executable == trusted


def test_returns_none_when_only_hijacked_interpreter_exists(tool_dir: Path) -> None:
    _fake_program(tool_dir, "python3")
    _fake_program(tool_dir, "python")
    resolver = SystemLaunchResolver(StaticEnvironment(tool_dir), "posix")

    assert resolver.resolve(Language.PYTHON, tool_dir / "main.py") is None


def test_symlinked_interpreter_pointing_into_tool_is_rejected(system_bin: Path, tool_dir: Path) -> None:
    hijacked = _fake_program(tool_dir, "bash")
    system_bin.mkdir(parents=True)
    (system_bin / "bash").symlink_to(hijacked)
    resolver = SystemLaunchResolver(StaticEnvironment(system_bin), "posix")

    assert resolver.resolve(Language.SHELL, tool_dir / "run.sh") is None


def test_relative_path_entries_are_ignored(tmp_path: Path, tool_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_program(tmp_path / "rel", "node")
    monkeypatch.chdir(tmp_path)
    resolver = SystemLaunchResolver(StaticEnvironment("rel", "."), "posix")

    assert resolver.resolve(Language.JAVASCRIPT, tool_dir / "index.js") is None


def test_falls_back_to_second_program(system_bin: Path, tool_dir: Path) -> None:
    shell = _fake_program(system_bin, "sh")
    resolver = SystemLaunchResolver(StaticEnvironment(system_bin), "posix")

    target = resolver.resolve(Language.SHELL, tool_dir / "run.sh")

    assert target is not None
    assert target.executable == shell


def test_powershell_receives_safe_prefix(system_bin: Path, tool_dir: Path) -> None:
    _fake_program(system_bin, "pwsh")
    resolver = SystemLaunchResolver(StaticEnvironment(system_bin), "posix")

    target = resolver.resolve(Language.POWERSHELL, tool_dir / "Invoke.ps1")

    assert target is not None
    assert target.prefix_arguments == POWERSHELL_PREFIX


@pytest.mark.parametrize(("entry", "prefix"), [("tool.jar", ("-jar",)), ("Main.java", ())])
def test_java_launch_depends_on_suffix(system_bin: Path, tool_dir: Path, entry: str, prefix: tuple[str, ...]) -> None:
    _fake_program(system_bin, "java")
    resolver = SystemLaunchResolver(StaticEnvironment(system_bin), "posix")

    target = resolver.resolve(Language.JAVA, tool_dir / entry)

    assert target is not None
    assert target.prefix_arguments == prefix


def test_java_without_known_suffix_is_unresolved(system_bin: Path, tool_dir: Path) -> None:
    _fake_program(system_bin, "java")
    resolver = SystemLaunchResolver(StaticEnvironment(system_bin), "posix")

    assert resolver.resolve(Language.JAVA, tool_dir / "Main.class") is None


@pytest.mark.parametrize("language", [Language.GO, Language.RUST, Language.TYPESCRIPT, Language.DOCUMENTATION])
def test_languages_without_interpreter_are_unresolved(system_bin: Path, tool_dir: Path, language: Language) -> None:
    for program in ("go", "rustc", "tsc", "python3"):
        _fake_program(system_bin, program)
    resolver = SystemLaunchResolver(StaticEnvironment(system_bin), "posix")

    assert resolver.resolve(language, tool_dir / "main") is None


def test_native_binary_resolves_to_itself_when_executable(tool_dir: Path) -> None:
    binary = _fake_program(tool_dir, "implant")
    resolver = SystemLaunchResolver(StaticEnvironment(), "posix")

    target = resolver.resolve(Language.BINARY, binary)

    assert target is not None
    assert target.executable == binary


def test_native_binary_without_execute_bit_is_unresolved(tool_dir: Path) -> None:
    binary = tool_dir / "implant"
    binary.write_bytes(b"\x7fELF")
    binary.chmod(0o644)

    assert SystemLaunchResolver(StaticEnvironment(), "posix").resolve(Language.BINARY, binary) is None


def test_windows_native_binary_requires_exe_suffix(tool_dir: Path) -> None:
    executable = _fake_program(tool_dir, "agent.exe")
    script = _fake_program(tool_dir, "agent.bat")
    resolver = SystemLaunchResolver(StaticEnvironment(), "nt")

    assert resolver.resolve(Language.BINARY, executable) is not None
    assert resolver.resolve(Language.BINARY, script) is None


def test_available_interpreters_lists_found_programs(system_bin: Path) -> None:
    python = _fake_program(system_bin, "python3")
    bash = _fake_program(system_bin, "bash")
    resolver = SystemLaunchResolver(StaticEnvironment(system_bin), "posix")

    assert resolver.available_interpreters() == {"python3": python, "bash": bash}
