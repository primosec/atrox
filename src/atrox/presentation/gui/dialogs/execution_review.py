from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from atrox.application.dto import ExecutionPlan, ExecutionRequest
from atrox.domain.entities import Tool
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.forms import dialog_buttons
from atrox.presentation.gui.dialogs.parameter_form import ParameterForm, ParameterValues
from atrox.presentation.gui.feedback import describe_error
from atrox.presentation.gui.presenters.arguments import ArgumentSyntaxError, split_arguments
from atrox.presentation.gui.presenters.execution_plan import describe_plan
from atrox.presentation.gui.theme import Level, level_color, monospace_font
from atrox.presentation.gui.widgets.banner import Banner
from atrox.presentation.gui.widgets.key_value_view import KeyValueView
from atrox.presentation.gui.widgets.style import make_button, scrollable

HOST_WARNING = (
    "Execução no host: o processo terá as permissões do seu usuário, sem isolamento de sistema de arquivos "
    "ou de rede. Execute apenas ferramentas revisadas e em alvos autorizados."
)
STALE_PLAN_MESSAGE = "Os parâmetros ou argumentos mudaram. Clique em Revisar plano para recalcular antes de executar."


class ExecutionReviewDialog(QDialog):
    def __init__(
        self,
        context: GuiContext,
        tool: Tool,
        parent: QWidget | None = None,
        *,
        initial_values: ParameterValues = (),
    ) -> None:
        super().__init__(parent)
        self._context = context
        self._tool = tool
        self._plan: ExecutionPlan | None = None
        self._planned_input: tuple[ParameterValues, str] | None = None
        self.setWindowTitle(f"Revisão de execução: {tool.name}")
        self.setMinimumSize(780, 720)
        self._arguments = QLineEdit()
        self._arguments.setFont(monospace_font())
        self._arguments.setPlaceholderText("Argumentos da ferramenta, por exemplo --alvo 10.0.0.5 --modo passivo")
        self._arguments.textChanged.connect(self._update_state)
        self._arguments.returnPressed.connect(self.request_plan)
        self._parameters = ParameterForm(tool.parameters)
        self._parameters.set_values(initial_values)
        self._parameters.changed.connect(self._update_state)
        self._status = QLabel()
        self._status.setWordWrap(True)
        self._details = KeyValueView()
        self._host_banner = Banner(HOST_WARNING, Level.CRITICAL)
        self._host_banner.setVisible(False)
        self._warnings = self._message_list()
        self._blockers = self._message_list()
        self._confirm = QCheckBox("Revisei o comando, os argumentos, o ambiente e autorizo esta execução")
        self._confirm.toggled.connect(self._update_state)
        buttons, self._execute_button = dialog_buttons("Executar")
        buttons.accepted.connect(self._approve)
        buttons.rejected.connect(self.reject)
        self._build_layout(buttons)
        self._update_state()

    @property
    def execute_button(self) -> QPushButton:
        return self._execute_button

    @property
    def confirmation(self) -> QCheckBox:
        return self._confirm

    @property
    def arguments_input(self) -> QLineEdit:
        return self._arguments

    @property
    def parameter_form(self) -> ParameterForm:
        return self._parameters

    @property
    def approved_plan(self) -> ExecutionPlan | None:
        return self._plan if self._can_execute() else None

    def request_plan(self) -> None:
        try:
            arguments = split_arguments(self._arguments.text())
        except ArgumentSyntaxError as error:
            self._show_status(str(error), Level.CRITICAL)
            return
        planned_input = self._current_input()
        request = ExecutionRequest(tool_id=self._tool.id or 0, arguments=arguments, parameter_values=planned_input[0])
        self._show_status("Calculando plano de execução", Level.NEUTRAL)
        self._context.tasks.run(
            lambda: self._context.container.executions.plan(request),
            on_success=lambda plan: self.show_plan(plan, planned_input),
            on_error=self._on_plan_error,
        )

    def show_plan(self, plan: ExecutionPlan, planned_input: tuple[ParameterValues, str] | None = None) -> None:
        self._plan = plan
        self._planned_input = self._current_input() if planned_input is None else planned_input
        self._details.set_rows(describe_plan(plan))
        self._host_banner.setVisible(plan.profile is not None and plan.profile.runs_on_host)
        self._fill(self._warnings, plan.warnings, Level.WARNING, "Nenhum aviso.")
        self._fill(self._blockers, plan.blockers, Level.CRITICAL, "Nenhum bloqueio.")
        self._confirm.setChecked(False)
        if plan.can_execute:
            self._show_status("Plano válido. Confirme para habilitar a execução.", Level.SUCCESS)
        else:
            self._show_status("A execução está bloqueada pelos motivos listados.", Level.CRITICAL)
        self._update_state()

    def _build_layout(self, buttons: QWidget) -> None:
        arguments_row = QHBoxLayout()
        arguments_row.addWidget(self._arguments, 1)
        arguments_row.addWidget(make_button("Revisar plano", self.request_plan))
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        if self._tool.parameters:
            layout.addWidget(QLabel("Parâmetros da ferramenta (* obrigatório)"))
            layout.addWidget(self._parameters)
        layout.addWidget(QLabel("Argumentos adicionais" if self._tool.parameters else "Argumentos"))
        layout.addLayout(arguments_row)
        layout.addWidget(self._status)
        layout.addWidget(scrollable(self._details), 1)
        layout.addWidget(self._host_banner)
        layout.addWidget(QLabel("Avisos"))
        layout.addWidget(self._warnings)
        layout.addWidget(QLabel("Bloqueios"))
        layout.addWidget(self._blockers)
        layout.addWidget(self._confirm)
        layout.addWidget(buttons)

    def _approve(self) -> None:
        if self._can_execute():
            self.accept()

    def _current_input(self) -> tuple[ParameterValues, str]:
        return self._parameters.values(), self._arguments.text()

    def _plan_is_current(self) -> bool:
        return self._plan is not None and self._planned_input == self._current_input()

    def _can_execute(self) -> bool:
        return (
            self._plan is not None and self._plan.can_execute and self._plan_is_current() and self._confirm.isChecked()
        )

    def _update_state(self) -> None:
        executable = self._plan is not None and self._plan.can_execute and self._plan_is_current()
        self._confirm.setEnabled(executable)
        if not executable and self._confirm.isChecked():
            self._confirm.setChecked(False)
        if self._plan is not None and not self._plan_is_current():
            self._show_status(STALE_PLAN_MESSAGE, Level.WARNING)
        self._execute_button.setEnabled(self._can_execute())

    def _on_plan_error(self, error: BaseException) -> None:
        self._plan = None
        self._show_status(describe_error(error), Level.CRITICAL)
        self._update_state()

    def _show_status(self, text: str, level: Level) -> None:
        self._status.setText(text)
        self._status.setStyleSheet(f"color: {level_color(level)};")

    @staticmethod
    def _message_list() -> QListWidget:
        widget = QListWidget()
        widget.setWordWrap(True)
        widget.setMaximumHeight(84)
        widget.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        return widget

    @staticmethod
    def _fill(widget: QListWidget, messages: tuple[str, ...], level: Level, empty: str) -> None:
        widget.clear()
        if not messages:
            widget.addItem(empty)
            return
        for message in messages:
            item = QListWidgetItem(message)
            item.setForeground(QColor(level_color(level)))
            widget.addItem(item)
