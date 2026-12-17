from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from installer.builder import BinaryBuilder
from installer.cli_args import InstallerOptions, parse_arguments
from installer.console import Console
from installer.errors import ElevatedPrivilegesError, ExitCode, InstallerError
from installer.launcher import ApplicationLauncher
from installer.layout import ProjectLayout
from installer.platform_probe import PlatformInfo, probe_platform
from installer.process import CommandRunner
from installer.project_metadata import read_project_version
from installer.prompts import Prompter
from installer.setup_wizard import SetupWizard
from installer.shortcuts import ShortcutInstaller
from installer.state import InstallState, InstallStateStore
from installer.status_report import StatusReport
from installer.uninstaller import Uninstaller
from installer.user_data import UserDataLocator
from installer.venv_manager import VirtualEnvironmentManager


class InstallerApplication:
    def __init__(
        self,
        *,
        layout: ProjectLayout,
        platform: PlatformInfo,
        console: Console,
        prompter: Prompter,
        environ: Mapping[str, str],
        home: Path,
        runner: CommandRunner | None = None,
    ) -> None:
        self._layout = layout
        self._platform = platform
        self._console = console
        self._prompter = prompter
        self._environ = environ
        self._home = home
        self._runner = runner or CommandRunner()
        self._store = InstallStateStore(layout.state_file)
        self._shortcuts = ShortcutInstaller(platform.os_family, environ, home)

    def run(self, options: InstallerOptions) -> int:
        try:
            return self._dispatch(options)
        except InstallerError as error:
            self._report(error)
            return error.exit_code
        except KeyboardInterrupt:
            self._console.line()
            self._console.warning("Interrompido pelo usuário.")
            return ExitCode.ABORTED

    def _dispatch(self, options: InstallerOptions) -> int:
        if self._platform.is_elevated:
            raise ElevatedPrivilegesError
        if options.status:
            StatusReport(self._layout, self._platform, self._console).render(self._store.load())
            return ExitCode.SUCCESS
        if options.uninstall:
            return self._uninstaller().run()
        state = self._resolve_state(options)
        if options.no_launch:
            return ExitCode.SUCCESS
        launcher = ApplicationLauncher(self._layout, self._runner, self._environ)
        return launcher.launch(state, options.app_arguments)

    def _resolve_state(self, options: InstallerOptions) -> InstallState:
        previous = None if options.reconfigure else self._store.load()
        if previous is not None and previous.os_family is not self._platform.os_family:
            self._console.warning(
                f"A instalação registrada é para {previous.os_family.label}; iniciando uma nova configuração."
            )
            previous = None
        if previous is not None and options.conflicts_with(previous.mode, previous.distribution):
            self._console.info("Os argumentos pedem outra configuração; reinstalando.")
            previous = None
        if previous is not None:
            return previous
        self._console.banner(read_project_version(self._layout.pyproject_file))
        return self._wizard().run(options)

    def _wizard(self) -> SetupWizard:
        return SetupWizard(
            layout=self._layout,
            platform=self._platform,
            console=self._console,
            prompter=self._prompter,
            store=self._store,
            environment=VirtualEnvironmentManager(
                self._layout,
                self._runner,
                self._console,
                self._platform.python_executable,
            ),
            builder=BinaryBuilder(self._layout, self._runner, self._console),
            shortcuts=self._shortcuts,
        )

    def _uninstaller(self) -> Uninstaller:
        return Uninstaller(
            layout=self._layout,
            console=self._console,
            prompter=self._prompter,
            store=self._store,
            shortcuts=self._shortcuts,
            locator=UserDataLocator(self._layout, self._runner, self._environ, self._home),
            home=self._home,
        )

    def _report(self, error: InstallerError) -> None:
        self._console.error(error.message)
        if error.hint:
            self._console.hint(error.hint)


def main(argv: Sequence[str] | None = None) -> int:
    options = parse_arguments(sys.argv[1:] if argv is None else argv)
    console = Console()
    platform = probe_platform()
    application = InstallerApplication(
        layout=ProjectLayout.locate(platform.os_family),
        platform=platform,
        console=console,
        prompter=Prompter(console, interactive=sys.stdin.isatty() and not options.assume_yes),
        environ=os.environ,
        home=Path.home(),
    )
    return application.run(options)
