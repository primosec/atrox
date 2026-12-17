from __future__ import annotations

import io
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from installer.app import InstallerApplication
from installer.cli_args import InstallerOptions
from installer.console import Console
from installer.errors import ExitCode
from installer.layout import ProjectLayout
from installer.models import DistributionFormat, InterfaceMode, OsFamily
from installer.platform_probe import PlatformInfo
from installer.process import CommandArgument, CommandRunner
from installer.prompts import Prompter
from installer.state import InstallState, InstallStateStore

pytestmark = pytest.mark.unit


class RecordingRunner(CommandRunner):
    def __init__(self) -> None:
        self.executed: list[list[str]] = []
        self.working_directories: list[Path] = []
        self.exit_codes: dict[str, int] = {}

    def call(
        self,
        arguments: Sequence[CommandArgument],
        *,
        cwd: Path,
        env: Mapping[str, str] | None = None,
    ) -> int:
        self.executed.append([str(argument) for argument in arguments])
        self.working_directories.append(cwd)
        return self.exit_codes.get(str(arguments[0]), 0)

    def delegate(self, arguments: Sequence[CommandArgument], *, cwd: Path) -> int:
        return self.call(arguments, cwd=cwd)

    def capture(self, arguments: Sequence[CommandArgument], *, cwd: Path) -> str | None:
        return ""


class Harness:
    def __init__(self, root: Path, *, os_family: OsFamily = OsFamily.LINUX, elevated: bool = False) -> None:
        self.root = root
        self.layout = ProjectLayout(root, OsFamily.LINUX if os_family is OsFamily.OTHER else os_family)
        self.output = io.StringIO()
        self.errors = io.StringIO()
        self.runner = RecordingRunner()
        self.platform = PlatformInfo(
            os_family=os_family,
            os_name="Arch Linux",
            architecture="x86_64",
            python_version=(3, 14, 0),
            python_executable=Path("/usr/bin/python3"),
            has_display=False,
            is_elevated=elevated,
        )
        self.environ = {"XDG_DATA_HOME": str(root / "xdg-data"), "XDG_CONFIG_HOME": str(root / "xdg-config")}

    @property
    def store(self) -> InstallStateStore:
        return InstallStateStore(self.layout.state_file)

    def run(self, options: InstallerOptions) -> int:
        console = Console(self.output, self.errors, colors=False)
        application = InstallerApplication(
            layout=self.layout,
            platform=self.platform,
            console=console,
            prompter=Prompter(console, interactive=False),
            environ=self.environ,
            home=self.root / "home",
            runner=self.runner,
        )
        return application.run(options)

    def create_fake_venv(self) -> None:
        self.layout.venv_bin_dir.mkdir(parents=True)
        self.layout.venv_python.write_text("", encoding="utf-8")
        (self.layout.venv_dir / "pyvenv.cfg").write_text("home = /usr/bin\n", encoding="utf-8")
        for mode in InterfaceMode:
            self.layout.venv_entry_point(mode).write_text("", encoding="utf-8")

    def save_state(self, *, mode: InterfaceMode = InterfaceMode.CLI, os_family: OsFamily = OsFamily.LINUX) -> None:
        self.store.save(
            InstallState(
                mode=mode,
                distribution=DistributionFormat.SOURCE,
                os_family=os_family,
                created_at=datetime.now(UTC),
                python="/usr/bin/python3",
                venv=str(self.layout.venv_dir),
            )
        )


def test_first_run_installs_reusing_existing_venv_and_saves_state(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.create_fake_venv()

    exit_code = harness.run(InstallerOptions(no_launch=True))

    assert exit_code == ExitCode.SUCCESS
    state = harness.store.load()
    assert state is not None
    assert state.mode is InterfaceMode.CLI
    assert state.distribution is DistributionFormat.SOURCE
    assert harness.runner.executed == [
        [
            str(harness.layout.venv_python),
            "-m",
            "pip",
            "install",
            "--require-virtualenv",
            "--disable-pip-version-check",
            "--no-input",
            "--editable",
            ".",
        ]
    ]
    assert "Reutilizando o ambiente virtual" in harness.output.getvalue()


def test_gui_choice_installs_gui_extra_without_creating_shortcut(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.create_fake_venv()

    harness.run(InstallerOptions(mode=InterfaceMode.GUI, no_launch=True))

    state = harness.store.load()
    assert state is not None
    assert state.mode is InterfaceMode.GUI
    assert state.shortcut == ""
    assert harness.runner.executed[-1][-1] == ".[gui]"
    assert not (tmp_path / "xdg-data" / "applications").exists()


def test_fast_path_launches_installed_entry_point_with_arguments(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.create_fake_venv()
    harness.save_state()
    harness.runner.exit_codes[str(harness.layout.venv_entry_point(InterfaceMode.CLI))] = 7

    exit_code = harness.run(InstallerOptions(app_arguments=("doctor", "--json")))

    assert exit_code == 7
    assert harness.runner.executed == [[str(harness.layout.venv_entry_point(InterfaceMode.CLI)), "doctor", "--json"]]


def test_fast_path_uses_invocation_directory(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.create_fake_venv()
    harness.save_state()
    caller = tmp_path / "caller"
    caller.mkdir()
    harness.environ["ATROX_INVOCATION_DIR"] = str(caller)

    harness.run(InstallerOptions())

    assert harness.runner.working_directories == [caller]


def test_missing_executable_reports_incomplete_installation(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.save_state()

    exit_code = harness.run(InstallerOptions())

    assert exit_code == ExitCode.INCOMPLETE
    assert "--reconfigure" in harness.errors.getvalue()


def test_elevated_execution_is_refused(tmp_path: Path) -> None:
    harness = Harness(tmp_path, elevated=True)

    exit_code = harness.run(InstallerOptions(status=True))

    assert exit_code == ExitCode.ELEVATED
    assert "privilégios elevados" in harness.errors.getvalue()
    assert harness.runner.executed == []


def test_unsupported_platform_is_refused(tmp_path: Path) -> None:
    harness = Harness(tmp_path, os_family=OsFamily.OTHER)

    exit_code = harness.run(InstallerOptions(no_launch=True))

    assert exit_code == ExitCode.UNSUPPORTED
    assert harness.runner.executed == []


def test_corrupted_state_is_reported_without_traceback(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.layout.state_dir.mkdir()
    harness.layout.state_file.write_text("mode = [", encoding="utf-8")

    exit_code = harness.run(InstallerOptions())

    assert exit_code == ExitCode.FAILURE
    assert "Traceback" not in harness.errors.getvalue()
    assert "--reconfigure" in harness.errors.getvalue()


def test_reconfigure_ignores_corrupted_state(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.create_fake_venv()
    harness.layout.state_dir.mkdir()
    harness.layout.state_file.write_text("mode = [", encoding="utf-8")

    exit_code = harness.run(InstallerOptions(reconfigure=True, no_launch=True))

    assert exit_code == ExitCode.SUCCESS
    assert harness.store.load() is not None


def test_state_from_other_operating_system_triggers_new_setup(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.create_fake_venv()
    harness.save_state(os_family=OsFamily.WINDOWS)

    harness.run(InstallerOptions(no_launch=True))

    state = harness.store.load()
    assert state is not None
    assert state.os_family is OsFamily.LINUX


def test_conflicting_mode_argument_triggers_reinstall(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.create_fake_venv()
    harness.save_state(mode=InterfaceMode.CLI)

    harness.run(InstallerOptions(mode=InterfaceMode.GUI, no_launch=True))

    state = harness.store.load()
    assert state is not None
    assert state.mode is InterfaceMode.GUI


def test_status_without_installation(tmp_path: Path) -> None:
    harness = Harness(tmp_path)

    assert harness.run(InstallerOptions(status=True)) == ExitCode.SUCCESS
    assert "Nenhuma instalação registrada" in harness.output.getvalue()


def test_non_interactive_uninstall_keeps_everything(tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.create_fake_venv()
    harness.save_state()
    user_data = tmp_path / "xdg-data" / "atrox"
    user_data.mkdir(parents=True)

    exit_code = harness.run(InstallerOptions(uninstall=True))

    assert exit_code == ExitCode.SUCCESS
    assert harness.layout.venv_dir.is_dir()
    assert harness.layout.state_file.is_file()
    assert user_data.is_dir()
