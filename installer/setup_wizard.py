from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from installer.builder import BinaryBuilder
from installer.cli_args import InstallerOptions
from installer.console import Console
from installer.errors import UnsupportedPlatformError, UserAbortedError
from installer.launcher import resolve_launch_target
from installer.layout import ProjectLayout
from installer.models import DistributionFormat, InterfaceMode, OsFamily
from installer.platform_probe import PlatformInfo
from installer.prompts import MenuOption, Prompter
from installer.shortcuts import ShortcutInstaller
from installer.state import InstallState, InstallStateStore
from installer.venv_manager import VirtualEnvironmentManager, extras_for, requirement_spec


def default_interface_mode(platform: PlatformInfo) -> InterfaceMode:
    return InterfaceMode.GUI if platform.has_display else InterfaceMode.CLI


def run_command_hint(os_family: OsFamily) -> str:
    return "run.cmd" if os_family is OsFamily.WINDOWS else "./run.sh"


@dataclass(frozen=True, slots=True)
class InstallationChoice:
    mode: InterfaceMode
    distribution: DistributionFormat


class SetupWizard:
    def __init__(
        self,
        *,
        layout: ProjectLayout,
        platform: PlatformInfo,
        console: Console,
        prompter: Prompter,
        store: InstallStateStore,
        environment: VirtualEnvironmentManager,
        builder: BinaryBuilder,
        shortcuts: ShortcutInstaller,
    ) -> None:
        self._layout = layout
        self._platform = platform
        self._console = console
        self._prompter = prompter
        self._store = store
        self._environment = environment
        self._builder = builder
        self._shortcuts = shortcuts

    def run(self, options: InstallerOptions) -> InstallState:
        self._ensure_supported_platform()
        self._show_system_summary()
        choice = InstallationChoice(
            mode=options.mode or self._ask_mode(),
            distribution=options.distribution or self._ask_distribution(),
        )
        self._show_plan(choice)
        if not self._prompter.confirm("Confirmar e iniciar a instalação?", default=True):
            raise UserAbortedError("Instalação cancelada. Nada foi alterado.")
        return self._install(choice)

    def _install(self, choice: InstallationChoice) -> InstallState:
        self._environment.ensure()
        self._environment.install_project(extras_for(choice.mode, choice.distribution))
        binary = self._builder.build(choice.mode) if choice.distribution is DistributionFormat.BINARY else None
        state = InstallState(
            mode=choice.mode,
            distribution=choice.distribution,
            os_family=self._platform.os_family,
            created_at=datetime.now(UTC),
            python=str(self._platform.python_executable),
            venv=str(self._layout.venv_dir),
            binary=str(binary) if binary is not None else "",
        )
        shortcut = self._offer_shortcut(state)
        if shortcut is not None:
            state = replace(state, shortcut=str(shortcut))
        self._store.save(state)
        self._console.success(f"Configuração salva em {self._store.path}")
        command = run_command_hint(self._platform.os_family)
        self._console.info(f"Nas próximas execuções, {command} inicia o ATROX diretamente.")
        return state

    def _ensure_supported_platform(self) -> None:
        if self._platform.os_family is OsFamily.OTHER:
            raise UnsupportedPlatformError(
                f"Sistema operacional não suportado: {self._platform.os_name}.",
                "O ATROX suporta Linux e Windows 10/11.",
            )

    def _show_system_summary(self) -> None:
        self._console.heading("Sistema detectado")
        self._console.key_values(
            [
                ("Sistema", f"{self._platform.os_family.label} ({self._platform.os_name})"),
                ("Arquitetura", self._platform.architecture),
                ("Python", f"{self._platform.python_version_text} em {self._platform.python_executable}"),
                ("Interface gráfica", "disponível" if self._platform.has_display else "não detectada"),
                ("Projeto", str(self._layout.root)),
            ]
        )
        if not self._platform.is_supported_architecture:
            self._console.warning(
                f"A arquitetura {self._platform.architecture} não é oficialmente testada. "
                "Dependências nativas podem não ter pacotes prontos."
            )
        if not self._platform.has_display:
            self._console.warning(
                "Nenhum servidor gráfico detectado (DISPLAY e WAYLAND_DISPLAY ausentes). "
                "O aplicativo desktop pode não abrir nesta sessão; a CLI foi definida como padrão."
            )

    def _ask_mode(self) -> InterfaceMode:
        options = [
            MenuOption(InterfaceMode.GUI, "Aplicativo desktop", "Interface gráfica Qt com tema escuro"),
            MenuOption(InterfaceMode.CLI, "CLI", "Linha de comando com modo interativo; instalação mais leve"),
        ]
        return self._prompter.choose("Interface", options, default_interface_mode(self._platform))

    def _ask_distribution(self) -> DistributionFormat:
        os_label = self._platform.os_family.label
        options = [
            MenuOption(
                DistributionFormat.SOURCE,
                "Executar a partir do código-fonte (recomendado para desenvolvimento)",
                "Usa o ambiente virtual .venv deste diretório",
            ),
            MenuOption(
                DistributionFormat.BINARY,
                f"Gerar binário standalone para {os_label}",
                "Usa PyInstaller; o build leva alguns minutos e só vale para este sistema",
            ),
        ]
        return self._prompter.choose("Formato", options, DistributionFormat.SOURCE)

    def _show_plan(self, choice: InstallationChoice) -> None:
        reuse = self._environment.exists()
        rows = [
            ("Interface", choice.mode.label),
            ("Formato", choice.distribution.label),
            ("Ambiente virtual", f"{self._layout.venv_dir} ({'reutilizar' if reuse else 'criar'})"),
            ("Pacote", f"pip install --editable {requirement_spec(extras_for(choice.mode, choice.distribution))}"),
        ]
        if choice.distribution is DistributionFormat.BINARY:
            rows.append(("Binário", str(self._layout.binary_path(choice.mode))))
        self._console.heading("Resumo da instalação")
        self._console.key_values(rows)
        self._console.info("A instalação baixa dependências do PyPI. O ATROX em si não exige internet para rodar.")

    def _offer_shortcut(self, state: InstallState) -> Path | None:
        location = self._shortcuts.location()
        if state.mode is not InterfaceMode.GUI or location is None:
            return None
        self._console.heading("Atalho no menu de aplicativos")
        self._console.info(f"Arquivo: {location}")
        if not self._prompter.confirm("Criar atalho para o aplicativo desktop?", default=False):
            return None
        icon = self._layout.gui_icon if self._layout.gui_icon.is_file() else None
        try:
            created = self._shortcuts.install(resolve_launch_target(self._layout, state), icon)
        except OSError as error:
            self._console.warning(f"Não foi possível criar o atalho: {error.strerror or error}")
            return None
        self._console.success(f"Atalho criado em {created}")
        return created
