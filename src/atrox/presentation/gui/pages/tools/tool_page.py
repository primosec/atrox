from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from atrox.application.dto import ToolOverview
from atrox.domain.entities import Category, ExecutionProfile
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.parameter_form import ParameterForm
from atrox.presentation.gui.pages.dashboard.sections import execution_entries
from atrox.presentation.gui.pages.tools.tool_actions import ToolActions
from atrox.presentation.gui.presenters.execution_result import RESULT_TITLE
from atrox.presentation.gui.presenters.tool_page import (
    NO_EXECUTION,
    STATE_LEVELS,
    breadcrumb,
    last_execution_rows,
    next_step,
    output_text,
    overview_rows,
    result_placeholder,
    shows_result,
    suggestion_text,
)
from atrox.presentation.gui.theme import Level, monospace_font
from atrox.presentation.gui.widgets.banner import Banner
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.key_value_view import KeyValueView
from atrox.presentation.gui.widgets.list_card import ListCard
from atrox.presentation.gui.widgets.pill import Pill, RiskBadge
from atrox.presentation.gui.widgets.result_view import ResultView
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button, scrollable

OUTPUT_MIN_HEIGHT = 140
FREE_ARGUMENTS_NOTICE = "A ferramenta não declara parâmetros; argumentos livres são informados na revisão do plano."


class ToolPageView(QWidget):
    back_requested = Signal()

    def __init__(
        self,
        context: GuiContext,
        actions: ToolActions,
        *,
        allow_execution: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._context = context
        self._actions = actions
        self._allow_execution = allow_execution
        self._overview: ToolOverview | None = None
        self._categories: Sequence[Category] = ()
        self._profiles: Sequence[ExecutionProfile] = ()
        self._breadcrumb = QLabel()
        self._breadcrumb.setProperty("role", "secondary")
        self._title = QLabel()
        self._title.setObjectName("PageTitle")
        self._title.setWordWrap(True)
        self._identifier = QLabel()
        self._identifier.setProperty("role", "secondary")
        self._identifier.setFont(monospace_font())
        self._state = Pill()
        self._risk = RiskBadge()
        self._next_step = Banner()
        self._summary = KeyValueView()
        self._suggestion = Banner(level=Level.ACCENT)
        self._parameters_card = Card("Parâmetros")
        self._parameter_form: ParameterForm | None = None
        self._free_arguments = QLabel(FREE_ARGUMENTS_NOTICE)
        self._free_arguments.setWordWrap(True)
        self._free_arguments.setProperty("role", "secondary")
        self._parameters_card.add_widget(self._free_arguments)
        self._last_execution = KeyValueView()
        self._output = QPlainTextEdit()
        self._output.setReadOnly(True)
        self._output.setFont(monospace_font())
        self._output.setMinimumHeight(OUTPUT_MIN_HEIGHT)
        self._history = ListCard("Execuções recentes", "Nenhuma execução desta ferramenta.")
        self._result = ResultView()
        self._result_card = Card(RESULT_TITLE)
        self._result_card.add_widget(self._result)
        self._run = make_button("Revisar plano e executar", self._run_tool, variant=ButtonVariant.PRIMARY)
        self._run.setVisible(allow_execution)
        self._approve = make_button("Revisar e aprovar", self._approve_suggested)
        self._profile = make_button("Perfil de execução", self._assign_profile)
        self._edit = make_button("Editar metadados", self._edit_tool)
        self._favorite = make_button("Favoritar", self._toggle_favorite)
        self._build_layout()

    @property
    def overview(self) -> ToolOverview | None:
        return self._overview

    @property
    def run_button(self) -> QPushButton:
        return self._run

    @property
    def approve_button(self) -> QPushButton:
        return self._approve

    @property
    def parameter_form(self) -> ParameterForm | None:
        return self._parameter_form

    @property
    def result_view(self) -> ResultView:
        return self._result

    @property
    def result_visible(self) -> bool:
        return self._result_card.isVisibleTo(self)

    @property
    def tool_id(self) -> int | None:
        return self._overview.tool.id if self._overview else None

    def set_reference_data(self, categories: Sequence[Category], profiles: Sequence[ExecutionProfile]) -> None:
        self._categories = categories
        self._profiles = profiles

    def load(self, tool_id: int) -> None:
        service = self._context.container.tool_overview
        self._context.tasks.run(lambda: service.overview(tool_id), on_success=self.show_overview)

    def reload(self) -> None:
        if self._overview is not None and self._overview.tool.id is not None:
            self.load(self._overview.tool.id)

    def show_overview(self, overview: ToolOverview) -> None:
        previous = self._overview
        self._overview = overview
        tool = overview.tool
        self._breadcrumb.setText(breadcrumb(overview))
        self._title.setText(tool.name)
        self._identifier.setText(str(tool.manifest_id) if tool.manifest_id else "")
        self._identifier.setVisible(tool.manifest_id is not None)
        self._state.set_state(overview.state.label, STATE_LEVELS[overview.state])
        self._risk.set_risk(tool.risk_level)
        self._next_step.set_message(*next_step(overview))
        self._summary.set_rows(overview_rows(overview))
        self._suggestion.set_message(suggestion_text(overview), Level.ACCENT)
        self._approve.setVisible(overview.awaits_approval)
        self._favorite.setText("Remover dos favoritos" if tool.favorite else "Favoritar")
        if previous is None or previous.tool.id != tool.id or previous.tool.parameters != tool.parameters:
            self._rebuild_parameters(overview)
        self._show_result(overview)
        self._last_execution.set_rows(last_execution_rows(overview.last_execution))
        self._output.setPlainText(output_text(overview))
        self._history.set_entries(execution_entries(overview.details.recent_executions))

    def _build_layout(self) -> None:
        header = QHBoxLayout()
        header.addWidget(self._breadcrumb, 1)
        header.addWidget(make_button("Voltar ao catálogo", self.back_requested.emit))
        badges = QHBoxLayout()
        badges.addWidget(self._state)
        badges.addWidget(self._risk)
        badges.addStretch(1)
        summary = Card("Resumo")
        summary.add_widget(self._summary)
        profile_actions = QHBoxLayout()
        for button in (self._approve, self._profile):
            profile_actions.addWidget(button)
        profile_actions.addStretch(1)
        summary.add_widget(self._suggestion)
        summary.body.addLayout(profile_actions)
        result = Card("Última execução")
        result.add_widget(self._last_execution)
        caption = QLabel("Fim da saída registrada, com segredos mascarados")
        caption.setProperty("role", "secondary")
        result.add_widget(caption)
        result.add_widget(self._output)
        actions = QHBoxLayout()
        actions.addWidget(self._run)
        actions.addStretch(1)
        actions.addWidget(self._edit)
        actions.addWidget(self._favorite)
        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(4, 0, 4, 0)
        column.setSpacing(12)
        column.addLayout(header)
        column.addWidget(self._title)
        column.addWidget(self._identifier)
        column.addLayout(badges)
        column.addWidget(self._next_step)
        column.addWidget(summary)
        column.addWidget(self._parameters_card)
        column.addLayout(actions)
        column.addWidget(self._result_card)
        column.addWidget(result)
        column.addWidget(self._history)
        column.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scrollable(content))

    def _show_result(self, overview: ToolOverview) -> None:
        self._result_card.setVisible(shows_result(overview))
        record = overview.last_execution
        placeholder = result_placeholder(overview)
        if record is not None and placeholder is None:
            self._result.show_record(record)
        else:
            self._result.show_message(placeholder or NO_EXECUTION)

    def _rebuild_parameters(self, overview: ToolOverview) -> None:
        if self._parameter_form is not None:
            self._parameter_form.setParent(None)
            self._parameter_form.deleteLater()
            self._parameter_form = None
        parameters = overview.tool.parameters
        self._free_arguments.setVisible(not parameters)
        if parameters:
            self._parameter_form = ParameterForm(parameters)
            self._parameters_card.add_widget(self._parameter_form)

    def _run_tool(self) -> None:
        if self._overview is None:
            return
        values = self._parameter_form.values() if self._parameter_form is not None else ()
        self._actions.run(self._overview.tool, values)

    def _approve_suggested(self) -> None:
        if self._overview is not None:
            self._actions.approve_suggested(self._overview.tool, self._profiles)

    def _assign_profile(self) -> None:
        if self._overview is not None:
            self._actions.assign_profile(self._overview.tool, self._profiles)

    def _edit_tool(self) -> None:
        if self._overview is not None:
            self._actions.edit(self._overview.tool, self._categories)

    def _toggle_favorite(self) -> None:
        if self._overview is not None:
            self._actions.toggle_favorite(self._overview.tool)
