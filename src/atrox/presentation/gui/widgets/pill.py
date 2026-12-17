from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from atrox.domain.value_objects import RiskLevel
from atrox.presentation.gui.presenters.labels import RISK_LABELS
from atrox.presentation.gui.theme import Level, risk_level
from atrox.presentation.gui.widgets.style import set_level


class Pill(QLabel):
    def __init__(self, text: str = "", level: Level = Level.NEUTRAL, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Pill")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_level(self, level)

    def set_state(self, text: str, level: Level) -> None:
        self.setText(text)
        set_level(self, level)


class RiskBadge(Pill):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(RISK_LABELS[RiskLevel.UNKNOWN], Level.NEUTRAL, parent)

    def set_risk(self, risk: RiskLevel) -> None:
        self.set_state(f"Risco {RISK_LABELS[risk].lower()}", risk_level(risk))
