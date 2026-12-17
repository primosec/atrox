from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog, QWidget

from atrox.domain.entities import IsolationAssessment, LabEnvironment, Snapshot
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.choice import ask_choice
from atrox.presentation.gui.dialogs.confirm import ask_confirmation
from atrox.presentation.gui.dialogs.lab_editor import LabDraft, LabEditorDialog
from atrox.presentation.gui.feedback import show_info

T = TypeVar("T")


class LabOperations(QObject):
    changed = Signal()
    assessment_ready = Signal(object)

    def __init__(self, context: GuiContext, owner: QWidget) -> None:
        super().__init__(owner)
        self._context = context
        self._owner = owner

    def register(self, machines: Sequence[str], default_uri: str) -> None:
        dialog = LabEditorDialog(machines, default_uri, self._owner)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        draft = dialog.draft()
        self._run(lambda: self._register(draft), lambda _: self.changed.emit())

    def remove(self, lab: LabEnvironment) -> None:
        confirmed = ask_confirmation(
            self._owner,
            "Remover laboratório",
            f"Remover o cadastro {lab.name}? A VM {lab.domain_name} não é alterada nem apagada.",
            confirm_text="Remover",
            destructive=True,
        )
        if confirmed:
            lab_id = lab.id or 0
            self._run(lambda: self._context.container.labs.remove(lab_id), lambda _: self.changed.emit())

    def assess(self, lab: LabEnvironment) -> None:
        lab_id = lab.id or 0
        self._run(lambda: self._context.container.labs.assess(lab_id), self.assessment_ready.emit)

    def start(self, lab: LabEnvironment) -> None:
        confirmed = ask_confirmation(
            self._owner,
            "Iniciar VM",
            f"Iniciar a VM {lab.domain_name}? O isolamento é avaliado antes; laboratórios de malware com achados "
            "críticos não são iniciados.",
            confirm_text="Iniciar",
        )
        if confirmed:
            lab_id = lab.id or 0
            self._run(
                lambda: self._context.container.labs.start(lab_id, confirmed=True),
                self._after_start,
            )

    def shutdown(self, lab: LabEnvironment) -> None:
        confirmed = ask_confirmation(
            self._owner,
            "Desligar VM",
            f"Solicitar o desligamento da VM {lab.domain_name}?",
            confirm_text="Desligar",
            destructive=True,
        )
        if confirmed:
            lab_id = lab.id or 0
            self._run(
                lambda: self._context.container.labs.shutdown(lab_id, confirmed=True),
                lambda _: self._notify("Desligamento solicitado", f"A VM {lab.domain_name} está sendo desligada."),
            )

    def revert(self, lab: LabEnvironment) -> None:
        lab_id = lab.id or 0
        self._run(
            lambda: tuple(self._context.container.labs.snapshots(lab_id)),
            lambda snapshots: self._choose_snapshot(lab, snapshots),
        )

    def _choose_snapshot(self, lab: LabEnvironment, snapshots: tuple[Snapshot, ...]) -> None:
        names = [snapshot.name for snapshot in snapshots]
        if lab.clean_snapshot in names:
            names.remove(lab.clean_snapshot)
            names.insert(0, lab.clean_snapshot)
        if not names:
            self._notify("Sem snapshots", f"A VM {lab.domain_name} não possui snapshots.")
            return
        selected = ask_choice(
            self._owner,
            "Reverter snapshot",
            f"Selecione o snapshot da VM {lab.domain_name}. O estado atual da VM será descartado.",
            names,
        )
        if selected is None:
            return
        confirmed = ask_confirmation(
            self._owner,
            "Confirmar reversão",
            f"Reverter {lab.domain_name} para {selected}? Alterações posteriores ao snapshot serão perdidas.",
            confirm_text="Reverter",
            destructive=True,
        )
        if confirmed:
            lab_id = lab.id or 0
            self._run(
                lambda: self._context.container.labs.revert(lab_id, selected, confirmed=True),
                lambda _: self._notify("Snapshot revertido", f"{lab.domain_name} revertida para {selected}."),
            )

    def _register(self, draft: LabDraft) -> LabEnvironment:
        return self._context.container.labs.register(
            draft.name,
            draft.purpose,
            draft.domain_name,
            clean_snapshot=draft.clean_snapshot,
            notes=draft.notes,
            connection_uri=draft.connection_uri or None,
        )

    def _after_start(self, assessment: IsolationAssessment) -> None:
        self.assessment_ready.emit(assessment)
        self._notify("VM iniciada", f"A VM {assessment.machine.name} foi iniciada.")

    def _notify(self, title: str, message: str) -> None:
        show_info(self._owner, title, message)
        self.changed.emit()

    def _run(self, job: Callable[[], T], on_success: Callable[[T], None]) -> None:
        self._context.tasks.run(job, on_success=on_success)
