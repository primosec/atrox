from __future__ import annotations

from pathlib import Path

from installer.console import Console
from installer.errors import IncompleteInstallationError
from installer.layout import ProjectLayout
from installer.models import InterfaceMode
from installer.process import CommandRunner


class BinaryBuilder:
    def __init__(self, layout: ProjectLayout, runner: CommandRunner, console: Console) -> None:
        self._layout = layout
        self._runner = runner
        self._console = console

    def build(self, mode: InterfaceMode) -> Path:
        self._console.heading(f"Gerando binário standalone: {mode.label}")
        self._console.info("O build com PyInstaller pode levar alguns minutos.")
        self._runner.run(
            [self._layout.venv_python, "-I", self._layout.build_script, "--target", mode.value],
            cwd=self._layout.root,
        )
        artifact = self._layout.binary_path(mode)
        if not artifact.is_file():
            raise IncompleteInstallationError(
                f"O build terminou, mas o binário esperado não foi encontrado: {artifact}",
                "Consulte a saída do PyInstaller acima e o diretório build/ para detalhes.",
            )
        self._console.success(f"Binário gerado em {artifact}")
        return artifact
