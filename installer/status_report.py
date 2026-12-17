from __future__ import annotations

from pathlib import Path

from installer.console import Console
from installer.launcher import resolve_launch_target
from installer.layout import ProjectLayout
from installer.platform_probe import PlatformInfo
from installer.setup_wizard import run_command_hint
from installer.state import InstallState


def describe_path(path: Path) -> str:
    return f"{path} ({'presente' if path.exists() else 'ausente'})"


class StatusReport:
    def __init__(self, layout: ProjectLayout, platform: PlatformInfo, console: Console) -> None:
        self._layout = layout
        self._platform = platform
        self._console = console

    def render(self, state: InstallState | None) -> None:
        self._console.heading("Sistema atual")
        self._console.key_values(
            [
                ("Sistema", f"{self._platform.os_family.label} ({self._platform.os_name})"),
                ("Arquitetura", self._platform.architecture),
                ("Python", self._platform.python_version_text),
                ("Projeto", str(self._layout.root)),
            ]
        )
        self._console.heading("Instalação registrada")
        if state is None:
            self._console.info("Nenhuma instalação registrada neste diretório.")
            self._console.info(f"Execute {run_command_hint(self._platform.os_family)} para iniciar o assistente.")
            return
        rows = [
            ("Interface", state.mode.label),
            ("Formato", state.distribution.label),
            ("Sistema registrado", state.os_family.label),
            ("Instalado em", state.created_at.astimezone().strftime("%d/%m/%Y %H:%M:%S %Z")),
            ("Python base", state.python),
            ("Ambiente virtual", describe_path(Path(state.venv))),
            ("Executável", describe_path(resolve_launch_target(self._layout, state))),
            ("Atalho", describe_path(Path(state.shortcut)) if state.shortcut else "não criado"),
        ]
        self._console.key_values(rows)
