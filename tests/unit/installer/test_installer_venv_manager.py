from __future__ import annotations

import io
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from installer.console import Console
from installer.errors import InstallerError
from installer.layout import ProjectLayout
from installer.models import DistributionFormat, InterfaceMode, OsFamily
from installer.process import CommandArgument, CommandRunner
from installer.venv_manager import VirtualEnvironmentManager, extras_for, requirement_spec

pytestmark = pytest.mark.unit


class RecordingRunner(CommandRunner):
    def __init__(self, *, probes_succeed: bool = True) -> None:
        self.executed: list[list[str]] = []
        self._probes_succeed = probes_succeed

    def call(
        self,
        arguments: Sequence[CommandArgument],
        *,
        cwd: Path,
        env: Mapping[str, str] | None = None,
    ) -> int:
        self.executed.append([str(argument) for argument in arguments])
        return 0

    def capture(self, arguments: Sequence[CommandArgument], *, cwd: Path) -> str | None:
        return "" if self._probes_succeed else None


def _manager(root: Path, runner: CommandRunner) -> VirtualEnvironmentManager:
    layout = ProjectLayout(root, OsFamily.LINUX)
    console = Console(io.StringIO(), io.StringIO(), colors=False)
    return VirtualEnvironmentManager(layout, runner, console, Path("/usr/bin/python3"))


def _fake_venv(root: Path) -> None:
    bin_dir = root / ".venv" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "python").write_text("", encoding="utf-8")
    (root / ".venv" / "pyvenv.cfg").write_text("home = /usr/bin\n", encoding="utf-8")


@pytest.mark.parametrize(
    ("mode", "distribution", "expected"),
    [
        (InterfaceMode.GUI, DistributionFormat.SOURCE, ("gui",)),
        (InterfaceMode.CLI, DistributionFormat.SOURCE, ()),
        (InterfaceMode.GUI, DistributionFormat.BINARY, ("gui", "build")),
        (InterfaceMode.CLI, DistributionFormat.BINARY, ("build",)),
    ],
)
def test_extras_for(mode: InterfaceMode, distribution: DistributionFormat, expected: tuple[str, ...]) -> None:
    assert extras_for(mode, distribution) == expected


def test_requirement_spec() -> None:
    assert requirement_spec([]) == "."
    assert requirement_spec(["gui", "build", "gui"]) == ".[build,gui]"


def test_existing_virtual_environment_is_reused(tmp_path: Path) -> None:
    _fake_venv(tmp_path)
    runner = RecordingRunner()

    _manager(tmp_path, runner).ensure()

    assert runner.executed == []


def test_missing_virtual_environment_is_created(tmp_path: Path) -> None:
    runner = RecordingRunner()

    _manager(tmp_path, runner).ensure()

    assert runner.executed[0] == ["/usr/bin/python3", "-m", "venv", str(tmp_path / ".venv")]
    assert runner.executed[1][-2:] == ["--upgrade", "pip"]


def test_broken_virtual_environment_is_not_overwritten(tmp_path: Path) -> None:
    _fake_venv(tmp_path)
    runner = RecordingRunner(probes_succeed=False)

    with pytest.raises(InstallerError, match="não é um ambiente virtual"):
        _manager(tmp_path, runner).ensure()

    assert runner.executed == []


def test_install_project_uses_editable_install_inside_venv(tmp_path: Path) -> None:
    runner = RecordingRunner()

    _manager(tmp_path, runner).install_project(("gui",))

    command = runner.executed[0]
    assert command[0] == str(tmp_path / ".venv" / "bin" / "python")
    assert "--require-virtualenv" in command
    assert command[-2:] == ["--editable", ".[gui]"]
