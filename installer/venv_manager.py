from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from installer.console import Console
from installer.errors import InstallerError
from installer.layout import ProjectLayout
from installer.models import DistributionFormat, InterfaceMode
from installer.process import CommandRunner

PYVENV_CONFIG_NAME = "pyvenv.cfg"
MINIMUM_PYTHON_CHECK = "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"
PIP_SAFETY_FLAGS = ("--require-virtualenv", "--disable-pip-version-check", "--no-input")


def extras_for(mode: InterfaceMode, distribution: DistributionFormat) -> tuple[str, ...]:
    extras: list[str] = []
    if mode is InterfaceMode.GUI:
        extras.append("gui")
    if distribution is DistributionFormat.BINARY:
        extras.append("build")
    return tuple(extras)


def requirement_spec(extras: Iterable[str]) -> str:
    unique = sorted(set(extras))
    return f".[{','.join(unique)}]" if unique else "."


class VirtualEnvironmentManager:
    def __init__(self, layout: ProjectLayout, runner: CommandRunner, console: Console, base_python: Path) -> None:
        self._layout = layout
        self._runner = runner
        self._console = console
        self._base_python = base_python

    def exists(self) -> bool:
        return self._layout.venv_python.is_file() and (self._layout.venv_dir / PYVENV_CONFIG_NAME).is_file()

    def is_usable(self) -> bool:
        return self.exists() and self._runner.succeeds(
            [self._layout.venv_python, "-c", MINIMUM_PYTHON_CHECK],
            cwd=self._layout.root,
        )

    def ensure(self) -> None:
        if self.is_usable():
            self._console.success(f"Reutilizando o ambiente virtual existente em {self._layout.venv_dir}")
            return
        if self._layout.venv_dir.exists():
            raise InstallerError(
                f"O diretório {self._layout.venv_dir} existe, mas não é um ambiente virtual Python 3.11+ válido.",
                "Remova-o manualmente ou execute com --uninstall antes de instalar novamente.",
            )
        self._console.heading("Criando ambiente virtual")
        self._runner.run([self._base_python, "-m", "venv", self._layout.venv_dir], cwd=self._layout.root)
        self._runner.run(
            [self._layout.venv_python, "-m", "pip", "install", *PIP_SAFETY_FLAGS, "--upgrade", "pip"],
            cwd=self._layout.root,
        )

    def install_project(self, extras: Iterable[str]) -> None:
        spec = requirement_spec(extras)
        self._console.heading(f"Instalando o ATROX e dependências ({spec})")
        self._runner.run(
            [self._layout.venv_python, "-m", "pip", "install", *PIP_SAFETY_FLAGS, "--editable", spec],
            cwd=self._layout.root,
        )
