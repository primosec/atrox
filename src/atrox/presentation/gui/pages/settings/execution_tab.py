from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from PySide6.QtWidgets import QComboBox, QVBoxLayout, QWidget

from atrox.application.settings import AppSettings
from atrox.domain.entities import ExecutionProfile
from atrox.presentation.gui.models.misc_columns import PROFILE_COLUMNS
from atrox.presentation.gui.pages.settings.form_widgets import form_group, hint, spin_box
from atrox.presentation.gui.widgets.record_table import RecordTable

CONFIRMATION_POLICY = (
    "Confirmação explícita é sempre exigida antes de cada execução e não pode ser desativada. "
    "Perfis de container e VM permanecem bloqueados até a integração do ambiente isolado."
)


class ExecutionTab(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._profiles: RecordTable[ExecutionProfile] = RecordTable(PROFILE_COLUMNS, key=lambda profile: profile.id)
        self._profiles.setMinimumHeight(220)
        self._timeout = spin_box(1, 86_400, "s")
        self._output = spin_box(1, 262_144, "KiB")
        self._default_profile = QComboBox()
        profiles, profiles_form = form_group("Perfis disponíveis")
        profiles_form.addRow(self._profiles)
        profiles_form.addRow(hint(CONFIRMATION_POLICY))
        defaults, defaults_form = form_group("Padrões")
        defaults_form.addRow("Timeout padrão", self._timeout)
        defaults_form.addRow("Limite de saída", self._output)
        defaults_form.addRow("Perfil padrão", self._default_profile)
        defaults_form.addRow(hint("Política de rede: definida por perfil. No host não há isolamento de rede."))
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.addWidget(profiles)
        layout.addWidget(defaults)
        layout.addStretch(1)

    def show_profiles(self, profiles: Sequence[ExecutionProfile]) -> None:
        selected = self._default_profile.currentText()
        self._profiles.set_records(profiles)
        self._default_profile.clear()
        self._default_profile.addItems([profile.slug for profile in profiles])
        if selected:
            self._default_profile.setCurrentText(selected)

    def load(self, settings: AppSettings) -> None:
        execution = settings.execution
        self._timeout.setValue(execution.default_timeout_seconds)
        self._output.setValue(execution.max_output_kib)
        if self._default_profile.findText(execution.default_profile) < 0:
            self._default_profile.addItem(execution.default_profile)
        self._default_profile.setCurrentText(execution.default_profile)

    def apply(self, settings: AppSettings) -> AppSettings:
        execution = replace(
            settings.execution,
            default_timeout_seconds=self._timeout.value(),
            max_output_kib=self._output.value(),
            default_profile=self._default_profile.currentText() or settings.execution.default_profile,
        )
        return replace(settings, execution=execution)
