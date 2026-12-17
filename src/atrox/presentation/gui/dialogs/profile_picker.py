from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from atrox.domain.entities import ExecutionProfile, Tool
from atrox.presentation.gui.dialogs.forms import current_data, dialog_buttons, fill_combo, select_data
from atrox.presentation.gui.presenters.formatting import format_bytes
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.banner import Banner

SUGGESTION_NOTICE = (
    "O perfil {slug} foi sugerido pelo manifesto da ferramenta. O manifesto não é confiável: "
    "aprove somente depois de revisar o código."
)
REVIEW_NOTICE = (
    "Associar um perfil que permite execução é uma decisão de revisão. Confirme que você leu o código, "
    "entende o comportamento da ferramenta e tem autorização para usá-la."
)


class ProfilePickerDialog(QDialog):
    def __init__(
        self,
        tool: Tool,
        profiles: Sequence[ExecutionProfile],
        parent: QWidget | None = None,
        *,
        suggested: ExecutionProfile | None = None,
    ) -> None:
        super().__init__(parent)
        title = "Revisar e aprovar" if suggested is not None else "Perfil de execução"
        self.setWindowTitle(f"{title}: {tool.name}")
        self.setMinimumWidth(520)
        self._profiles = {profile.id: profile for profile in profiles if profile.id is not None}
        self._combo = QComboBox()
        fill_combo(
            self._combo,
            [(f"{profile.name} ({profile.slug})", profile.id) for profile in self._profiles.values()],
            none_label="Nenhum perfil",
        )
        select_data(self._combo, suggested.id if suggested is not None else tool.execution_profile_id)
        self._description = QLabel()
        self._description.setWordWrap(True)
        self._description.setProperty("role", "secondary")
        self._reviewed = QCheckBox("Revisei esta ferramenta e autorizo o perfil selecionado")
        buttons, self._accept_button = dialog_buttons("Associar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self._combo.currentIndexChanged.connect(self._update_state)
        self._reviewed.toggled.connect(self._update_state)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        if suggested is not None:
            layout.addWidget(Banner(SUGGESTION_NOTICE.format(slug=suggested.slug), Level.ACCENT))
        layout.addWidget(Banner(REVIEW_NOTICE, Level.WARNING))
        for widget in (self._combo, self._description, self._reviewed, buttons):
            layout.addWidget(widget)
        self._update_state()

    @property
    def accept_button(self) -> QPushButton:
        return self._accept_button

    def selected_profile_id(self) -> int | None:
        return cast("int | None", current_data(self._combo))

    def _selected_profile(self) -> ExecutionProfile | None:
        profile_id = self.selected_profile_id()
        return self._profiles.get(profile_id) if profile_id is not None else None

    def _update_state(self) -> None:
        profile = self._selected_profile()
        requires_review = profile is not None and profile.permits_execution
        self._reviewed.setVisible(requires_review)
        self._accept_button.setEnabled(not requires_review or self._reviewed.isChecked())
        self._description.setText(self._describe(profile))

    @staticmethod
    def _describe(profile: ExecutionProfile | None) -> str:
        if profile is None:
            return "Sem perfil, a ferramenta permanece somente para consulta."
        network = "rede permitida" if profile.network_allowed else "rede bloqueada"
        return (
            f"{profile.description}. Isolamento: {profile.isolation.label}; {network}; "
            f"timeout de {profile.timeout_seconds}s; saída limitada a {format_bytes(profile.max_output_bytes)}."
        )
