from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

from atrox.application.settings import AppSettings
from atrox.presentation.gui.pages.settings.form_widgets import form_group, hint
from atrox.presentation.gui.theme import Level, monospace_font
from atrox.presentation.gui.widgets.banner import Banner

ISOLATION_NOTICE = (
    "Estar no QEMU/KVM não garante isolamento. O ATROX avalia a configuração declarada de cada VM e alerta sobre "
    "bridges, NAT, pastas e clipboard compartilhados. Para malware, use VM descartável com rede desativada."
)


class VirtualizationTab(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._uri = QLineEdit()
        self._uri.setFont(monospace_font())
        self._uri.setPlaceholderText("qemu:///system")
        self._default_lab = QLineEdit()
        self._default_lab.setPlaceholderText("Nome do laboratório padrão")
        group, form = form_group("Conexão libvirt")
        form.addRow("URI de conexão", self._uri)
        form.addRow("Laboratório padrão", self._default_lab)
        form.addRow(hint("Aceita URIs qemu: e qemu+ssh:. As ferramentas QEMU e virsh são localizadas pelo PATH."))
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.addWidget(group)
        layout.addWidget(Banner(ISOLATION_NOTICE, Level.WARNING))
        layout.addStretch(1)

    def load(self, settings: AppSettings) -> None:
        self._uri.setText(settings.virtualization.connection_uri)
        self._default_lab.setText(settings.virtualization.default_lab)

    def apply(self, settings: AppSettings) -> AppSettings:
        virtualization = replace(
            settings.virtualization,
            connection_uri=self._uri.text().strip(),
            default_lab=self._default_lab.text().strip(),
        )
        return replace(settings, virtualization=virtualization)
