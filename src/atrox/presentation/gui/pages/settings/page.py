from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from PySide6.QtWidgets import QHBoxLayout, QLabel, QTabWidget, QWidget

from atrox.application.settings import AppSettings
from atrox.domain.entities import ExecutionProfile
from atrox.domain.errors import ConfigurationError
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.feedback import describe_error
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.settings.directories_tab import DirectoriesTab
from atrox.presentation.gui.pages.settings.execution_tab import ExecutionTab
from atrox.presentation.gui.pages.settings.general_tab import GeneralTab
from atrox.presentation.gui.pages.settings.security_tab import SecurityTab
from atrox.presentation.gui.pages.settings.virtualization_tab import VirtualizationTab
from atrox.presentation.gui.theme import Level, level_color
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button, scrollable


class SettingsSection(Protocol):
    def load(self, settings: AppSettings) -> None: ...

    def apply(self, settings: AppSettings) -> AppSettings: ...


@dataclass(frozen=True, slots=True)
class SettingsData:
    settings: AppSettings
    profiles: tuple[ExecutionProfile, ...]


class SettingsPage(Page):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(
            context, "Configurações", "Preferências gerais, scanner, segurança, execução e virtualização.", parent
        )
        self._settings: AppSettings | None = None
        self._general = GeneralTab(context.container.paths)
        self._directories = DirectoriesTab(context.events)
        self._security = SecurityTab(context)
        self._execution = ExecutionTab()
        self._virtualization = VirtualizationTab()
        self._sections: Sequence[SettingsSection] = (
            self._general,
            self._directories,
            self._security,
            self._execution,
            self._virtualization,
        )
        tabs = QTabWidget()
        tabs.addTab(scrollable(self._general), "Geral")
        tabs.addTab(scrollable(self._directories), "Diretórios")
        tabs.addTab(scrollable(self._security), "Segurança")
        tabs.addTab(scrollable(self._execution), "Execução")
        tabs.addTab(scrollable(self._virtualization), "Virtualização")
        self._feedback = QLabel()
        self._feedback.setWordWrap(True)
        self._save = make_button("Salvar alterações", self.save, variant=ButtonVariant.PRIMARY)
        footer = QHBoxLayout()
        footer.addWidget(self._feedback, 1)
        footer.addWidget(make_button("Descartar alterações", self.refresh))
        footer.addWidget(self._save)
        self.content.addWidget(tabs, 1)
        self.content.addLayout(footer)

    def refresh(self) -> None:
        container = self.context.container

        def load() -> SettingsData:
            return SettingsData(settings=container.settings.current(), profiles=tuple(container.catalog.profiles()))

        self._security.refresh()
        self.context.tasks.run(load, on_success=self.show_settings)

    def show_settings(self, data: SettingsData) -> None:
        self._settings = data.settings
        self._execution.show_profiles(data.profiles)
        for section in self._sections:
            section.load(data.settings)
        self._show_feedback("", Level.NEUTRAL)

    def save(self) -> None:
        if self._settings is None:
            return
        try:
            updated = self._collect(self._settings)
        except ConfigurationError as error:
            self._show_feedback(str(error), Level.CRITICAL)
            return
        self._save.setEnabled(False)
        self.context.tasks.run(
            lambda: self.context.container.settings.update(updated),
            on_success=self._saved,
            on_error=self._save_failed,
        )

    def _collect(self, settings: AppSettings) -> AppSettings:
        for section in self._sections:
            settings = section.apply(settings)
        return settings

    def _saved(self, settings: AppSettings) -> None:
        self._settings = settings
        self._save.setEnabled(True)
        self._show_feedback("Configurações salvas.", Level.SUCCESS)
        self.context.events.settings_changed.emit(settings)

    def _save_failed(self, error: BaseException) -> None:
        self._save.setEnabled(True)
        self._show_feedback(describe_error(error), Level.CRITICAL)

    def _show_feedback(self, text: str, level: Level) -> None:
        self._feedback.setText(text)
        self._feedback.setStyleSheet(f"color: {level_color(level)};")
