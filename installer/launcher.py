from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from installer.errors import IncompleteInstallationError
from installer.layout import ProjectLayout
from installer.models import DistributionFormat
from installer.process import CommandRunner
from installer.state import RECONFIGURE_HINT, InstallState

INVOCATION_DIRECTORY_VARIABLE = "ATROX_INVOCATION_DIR"


def resolve_launch_target(layout: ProjectLayout, state: InstallState) -> Path:
    if state.distribution is DistributionFormat.BINARY:
        return Path(state.binary) if state.binary else layout.binary_path(state.mode)
    return layout.venv_entry_point(state.mode)


def resolve_working_directory(layout: ProjectLayout, environ: Mapping[str, str]) -> Path:
    requested = environ.get(INVOCATION_DIRECTORY_VARIABLE, "").strip()
    if requested and Path(requested).is_dir():
        return Path(requested)
    return layout.root


class ApplicationLauncher:
    def __init__(self, layout: ProjectLayout, runner: CommandRunner, environ: Mapping[str, str]) -> None:
        self._layout = layout
        self._runner = runner
        self._environ = environ

    def launch(self, state: InstallState, arguments: Sequence[str]) -> int:
        target = resolve_launch_target(self._layout, state)
        if not target.is_file():
            raise IncompleteInstallationError(f"Executável do ATROX não encontrado: {target}", RECONFIGURE_HINT)
        working_directory = resolve_working_directory(self._layout, self._environ)
        return self._runner.delegate([target, *arguments], cwd=working_directory)
