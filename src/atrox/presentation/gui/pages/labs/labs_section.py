from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSplitter, QVBoxLayout, QWidget

from atrox.domain.entities import IsolationAssessment, LabEnvironment
from atrox.domain.value_objects import LabPurpose
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.models.lab_columns import LAB_COLUMNS
from atrox.presentation.gui.pages.labs.lab_operations import LabOperations
from atrox.presentation.gui.pages.labs.overview import LabsOverview
from atrox.presentation.gui.widgets.findings_view import FindingsView
from atrox.presentation.gui.widgets.record_table import RecordTable
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button

ASSESSMENT_HINT = "Selecione um laboratório e clique em Avaliar isolamento para verificar a configuração da VM."


class LabsSection(QWidget):
    def __init__(
        self,
        context: GuiContext,
        *,
        purpose: LabPurpose | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._purpose = purpose
        self._overview: LabsOverview | None = None
        self._operations = LabOperations(context, self)
        self._table: RecordTable[LabEnvironment] = RecordTable(LAB_COLUMNS, key=lambda lab: lab.id)
        self._findings = FindingsView()
        self._findings.show_message(ASSESSMENT_HINT)
        self._register = make_button("Cadastrar laboratório", self._register_lab, variant=ButtonVariant.PRIMARY)
        self._assess = make_button("Avaliar isolamento", self._with_selected(self._operations.assess))
        self._start = make_button("Iniciar", self._with_selected(self._operations.start))
        self._stop = make_button("Desligar", self._with_selected(self._operations.shutdown))
        self._revert = make_button("Reverter snapshot", self._with_selected(self._operations.revert))
        self._remove = make_button(
            "Remover", self._with_selected(self._operations.remove), variant=ButtonVariant.DANGER
        )
        self._table.selection_changed.connect(self._update_state)
        self._operations.assessment_ready.connect(self._show_assessment)
        self._build_layout()
        self._update_state()

    @property
    def operations(self) -> LabOperations:
        return self._operations

    def show_overview(self, overview: LabsOverview) -> None:
        self._overview = overview
        labs = [lab for lab in overview.labs if self._purpose is None or lab.purpose is self._purpose]
        self._table.set_records(labs)
        self._update_state()

    def _build_layout(self) -> None:
        actions = QHBoxLayout()
        for button in (self._register, self._assess, self._start, self._stop, self._revert):
            actions.addWidget(button)
        actions.addStretch(1)
        actions.addWidget(self._remove)
        findings_area = QWidget()
        findings_layout = QVBoxLayout(findings_area)
        findings_layout.setContentsMargins(0, 0, 0, 0)
        caption = QLabel("Avaliação de isolamento")
        caption.setObjectName("SectionTitle")
        findings_layout.addWidget(caption)
        findings_layout.addWidget(self._findings, 1)
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self._table)
        splitter.addWidget(findings_area)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 10, 8, 8)
        layout.addLayout(actions)
        layout.addWidget(splitter, 1)

    def _register_lab(self) -> None:
        overview = self._overview
        machines = [machine.name for machine in overview.machines] if overview else []
        default_uri = overview.connection_uri if overview else "qemu:///system"
        self._operations.register(machines, default_uri)

    def _with_selected(self, action: Callable[[LabEnvironment], None]) -> Callable[[], None]:
        def invoke() -> None:
            lab = self._table.selected_record()
            if lab is not None:
                action(lab)

        return invoke

    def _show_assessment(self, assessment: object) -> None:
        if isinstance(assessment, IsolationAssessment):
            self._findings.show_assessment(assessment)

    def _update_state(self) -> None:
        selected = self._table.selected_record() is not None
        operational = self._overview is not None and self._overview.status.operational
        self._assess.setEnabled(selected and operational)
        self._start.setEnabled(selected and operational)
        self._stop.setEnabled(selected and operational)
        self._revert.setEnabled(selected and operational)
        self._remove.setEnabled(selected)
