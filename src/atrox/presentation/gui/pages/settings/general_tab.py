from __future__ import annotations

from dataclasses import replace

from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QComboBox, QLabel, QVBoxLayout, QWidget

from atrox.application.common import AppPaths
from atrox.application.settings import AppSettings, ThemeName
from atrox.presentation.gui.pages.settings.form_widgets import form_group, hint
from atrox.presentation.gui.theme import monospace_font
from atrox.presentation.gui.widgets.development_notice import DevelopmentNotice

DARK_THEME: ThemeName = "dark"
LIGHT_THEME: ThemeName = "light"
DEFAULT_LANGUAGE = "pt_BR"


class GeneralTab(QWidget):
    def __init__(self, paths: AppPaths, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = QComboBox()
        self._theme.addItem("Escuro", DARK_THEME)
        self._theme.addItem("Claro (em desenvolvimento)", LIGHT_THEME)
        model = self._theme.model()
        if isinstance(model, QStandardItemModel):
            item = model.item(1)
            if item is not None:
                item.setEnabled(False)
        self._language = QComboBox()
        self._language.addItem("Português (Brasil)", DEFAULT_LANGUAGE)
        appearance, appearance_form = form_group("Aparência e idioma")
        appearance_form.addRow("Tema", self._theme)
        appearance_form.addRow("Idioma", self._language)
        storage, storage_form = form_group("Armazenamento")
        storage_form.addRow("Dados", self._path_label(str(paths.data_dir)))
        storage_form.addRow("Configuração", self._path_label(str(paths.config_dir)))
        storage_form.addRow("Logs", self._path_label(str(paths.logs_dir)))
        storage_form.addRow("", hint("Para um diretório portátil, defina a variável ATROX_HOME antes de iniciar."))
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.addWidget(appearance)
        layout.addWidget(storage)
        layout.addWidget(
            DevelopmentNotice(
                "Inicialização e comportamento ao fechar",
                "Iniciar com o sistema e minimizar para a bandeja ainda não estão disponíveis.",
            )
        )
        layout.addStretch(1)

    def load(self, settings: AppSettings) -> None:
        self._theme.setCurrentIndex(max(self._theme.findData(settings.interface.theme), 0))

    def apply(self, settings: AppSettings) -> AppSettings:
        interface = replace(settings.interface, theme=DARK_THEME, language=DEFAULT_LANGUAGE)
        return replace(settings, interface=interface)

    @staticmethod
    def _path_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setFont(monospace_font())
        label.setWordWrap(True)
        return label
