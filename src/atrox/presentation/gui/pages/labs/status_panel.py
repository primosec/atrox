from __future__ import annotations

from PySide6.QtWidgets import QLabel, QWidget

from atrox.domain.ports import VirtualizationStatus
from atrox.presentation.gui.presenters.key_value import KeyValue
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.key_value_view import KeyValueView
from atrox.presentation.gui.widgets.pill import Pill


def _check(label: str, ok: bool, missing: str = "Não") -> KeyValue:
    return KeyValue(label, "Sim" if ok else missing, level=Level.SUCCESS if ok else Level.WARNING)


def status_rows(status: VirtualizationStatus, connection_uri: str) -> list[KeyValue]:
    return [
        _check("Plataforma suportada", status.supported_platform),
        _check("KVM disponível", status.kvm_available),
        _check("QEMU instalado", status.qemu_installed),
        _check("Cliente libvirt (virsh)", status.libvirt_client_installed),
        _check("Conexão libvirt acessível", status.libvirt_reachable),
        KeyValue("URI de conexão", connection_uri, monospace=True),
    ]


class VirtualizationStatusPanel(Card):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Virtualização", parent)
        self._state = Pill("Verificando", Level.NEUTRAL)
        self.add_header_widget(self._state)
        self._rows = KeyValueView()
        self._details = QLabel()
        self._details.setProperty("role", "secondary")
        self._details.setWordWrap(True)
        self.add_widget(self._rows)
        self.add_widget(self._details)
        self.body.addStretch(1)

    def show_status(self, status: VirtualizationStatus, connection_uri: str) -> None:
        if status.operational:
            self._state.set_state("Operacional", Level.SUCCESS)
        else:
            self._state.set_state("Indisponível", Level.WARNING)
        self._rows.set_rows(status_rows(status, connection_uri))
        self._details.setText("\n".join(status.details))
        self._details.setVisible(bool(status.details))
