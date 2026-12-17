from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget

from atrox.domain.entities import IsolationAssessment
from atrox.presentation.gui.presenters.labels import SEVERITY_LABELS
from atrox.presentation.gui.theme import Level, level_color, severity_level

ACCEPTABLE_VERDICT = "Configuração aceitável para a finalidade declarada"
REJECTED_VERDICT = "Configuração inadequada para a finalidade declarada: há achados críticos"


class FindingsView(QListWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWordWrap(True)
        self.setSelectionMode(QListWidget.SelectionMode.NoSelection)

    def show_assessment(self, assessment: IsolationAssessment) -> None:
        self.clear()
        if assessment.is_acceptable:
            self._add(ACCEPTABLE_VERDICT, Level.SUCCESS)
        else:
            self._add(REJECTED_VERDICT, Level.CRITICAL)
        for finding in assessment.findings:
            self._add(f"[{SEVERITY_LABELS[finding.severity]}] {finding.message}", severity_level(finding.severity))

    def show_message(self, message: str) -> None:
        self.clear()
        self._add(message, Level.NEUTRAL)

    def _add(self, text: str, level: Level) -> None:
        item = QListWidgetItem(text)
        item.setForeground(QColor(level_color(level)))
        self.addItem(item)
