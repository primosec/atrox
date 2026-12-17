from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog, QWidget

from atrox.domain.entities import Category, ExecutionProfile, Tool
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.confirm import ask_confirmation
from atrox.presentation.gui.dialogs.execution_review import ExecutionReviewDialog
from atrox.presentation.gui.dialogs.manual_tool import ManualToolDialog
from atrox.presentation.gui.dialogs.parameter_form import ParameterValues
from atrox.presentation.gui.dialogs.profile_picker import ProfilePickerDialog
from atrox.presentation.gui.dialogs.tool_editor import ToolEditorDialog


class ToolActions(QObject):
    changed = Signal()

    def __init__(self, context: GuiContext, owner: QWidget) -> None:
        super().__init__(owner)
        self._context = context
        self._owner = owner

    def edit(self, tool: Tool, categories: Sequence[Category]) -> None:
        dialog = ToolEditorDialog(tool, categories, self._owner)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        update = dialog.update_request()
        tool_id = tool.id or 0
        self._mutate(lambda: self._context.container.catalog.update(tool_id, update))

    def toggle_favorite(self, tool: Tool) -> None:
        tool_id = tool.id or 0
        favorite = not tool.favorite
        self._mutate(lambda: self._context.container.catalog.set_favorite(tool_id, favorite))

    def assign_profile(self, tool: Tool, profiles: Sequence[ExecutionProfile]) -> None:
        dialog = ProfilePickerDialog(tool, profiles, self._owner)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        tool_id = tool.id or 0
        profile_id = dialog.selected_profile_id()
        self._mutate(lambda: self._context.container.catalog.assign_profile(tool_id, profile_id))

    def approve_suggested(self, tool: Tool, profiles: Sequence[ExecutionProfile]) -> None:
        suggested = suggested_profile(tool, profiles)
        if suggested is None:
            return
        dialog = ProfilePickerDialog(tool, profiles, self._owner, suggested=suggested)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        tool_id = tool.id or 0
        profile_id = dialog.selected_profile_id()
        self._mutate(lambda: self._context.container.catalog.assign_profile(tool_id, profile_id))

    def remove(self, tool: Tool) -> None:
        confirmed = ask_confirmation(
            self._owner,
            "Remover do catálogo",
            f"Remover {tool.name} do catálogo? Os arquivos no disco não são apagados.",
            confirm_text="Remover",
            destructive=True,
        )
        if not confirmed:
            return
        tool_id = tool.id or 0
        self._mutate(lambda: self._context.container.catalog.remove(tool_id))

    def register_manual(self, categories: Sequence[Category]) -> None:
        dialog = ManualToolDialog(categories, self._owner)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        registration = dialog.registration()
        self._mutate(lambda: self._context.container.catalog.register(registration))

    def run(self, tool: Tool, initial_values: ParameterValues = ()) -> None:
        dialog = ExecutionReviewDialog(self._context, tool, self._owner, initial_values=initial_values)
        dialog.request_plan()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        plan = dialog.approved_plan
        if plan is not None:
            self._context.events.execution_approved.emit(plan)

    def _mutate(self, job: Callable[[], object]) -> None:
        self._context.tasks.run(job, on_success=lambda _: self.changed.emit())


def suggested_profile(tool: Tool, profiles: Sequence[ExecutionProfile]) -> ExecutionProfile | None:
    if not tool.suggested_profile:
        return None
    return next((profile for profile in profiles if profile.slug == tool.suggested_profile), None)


def awaits_approval(tool: Tool, profiles: Sequence[ExecutionProfile]) -> bool:
    suggested = suggested_profile(tool, profiles)
    return suggested is not None and suggested.id != tool.execution_profile_id
