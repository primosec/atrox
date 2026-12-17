from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QWidget

from atrox.application.session import SessionState
from atrox.domain.value_objects import DatabaseEncryption
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.pill import Pill
from atrox.presentation.gui.widgets.style import make_button

_SESSION_STATES: dict[SessionState, tuple[str, Level]] = {
    SessionState.ACTIVE: ("Sessão ativa", Level.SUCCESS),
    SessionState.LOCKED: ("Sessão bloqueada", Level.WARNING),
    SessionState.CLOSED: ("Sessão encerrada", Level.CRITICAL),
}


class TopBar(QFrame):
    search_submitted = Signal(str)
    lock_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self._search = QLineEdit()
        self._search.setPlaceholderText("Buscar ferramentas por nome, tag, caminho ou descrição")
        self._search.setClearButtonEnabled(True)
        self._search.setMinimumWidth(280)
        self._search.setMaximumWidth(520)
        self._search.returnPressed.connect(self._submit_search)
        self._encryption = Pill("Criptografia: verificando")
        self._session = Pill()
        self._lock = make_button("Bloquear", self.lock_requested.emit, tooltip="Bloquear a sessão (Ctrl+L)")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(10)
        layout.addWidget(self._search, 1)
        layout.addStretch(1)
        layout.addWidget(self._encryption)
        layout.addWidget(self._session)
        layout.addWidget(self._lock)
        self.set_session_state(SessionState.ACTIVE)

    def set_encryption(self, encryption: DatabaseEncryption) -> None:
        if encryption is DatabaseEncryption.SQLCIPHER:
            self._encryption.set_state("Banco criptografado (SQLCipher)", Level.SUCCESS)
            return
        self._encryption.set_state("Banco sem criptografia", Level.WARNING)

    def set_encryption_unknown(self) -> None:
        self._encryption.set_state("Criptografia: indisponível", Level.NEUTRAL)

    def set_session_state(self, state: SessionState) -> None:
        text, level = _SESSION_STATES[state]
        self._session.set_state(text, level)

    def encryption_text(self) -> str:
        return self._encryption.text()

    def _submit_search(self) -> None:
        self.search_submitted.emit(self._search.text().strip())
