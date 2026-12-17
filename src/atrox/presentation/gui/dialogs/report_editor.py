from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from atrox.domain.entities import ExecutionRecord, Tool
from atrox.presentation.gui.dialogs.forms import current_data, dialog_buttons, fill_combo
from atrox.presentation.gui.presenters.formatting import format_datetime
from atrox.presentation.gui.presenters.labels import STATUS_LABELS
from atrox.presentation.gui.theme import monospace_font
from atrox.presentation.gui.widgets.markdown_view import SafeMarkdownView

MAX_TITLE_LENGTH = 200
BODY_TEMPLATE = "## Objetivo\n\n## Escopo autorizado\n\n## Procedimentos\n\n## Resultados\n\n## Recomendações\n"


@dataclass(frozen=True, slots=True)
class ReportDraft:
    title: str
    body: str
    tool_id: int | None
    execution_id: int | None
    scope: str
    environment: str


@dataclass(frozen=True, slots=True)
class ReportFormOptions:
    tools: tuple[Tool, ...]
    executions: tuple[ExecutionRecord, ...]
    tool_names: Mapping[int, str]


class ReportEditorDialog(QDialog):
    def __init__(self, options: ReportFormOptions, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Novo relatório")
        self.setMinimumSize(760, 620)
        self._title = QLineEdit()
        self._title.setMaxLength(MAX_TITLE_LENGTH)
        self._tool = QComboBox()
        fill_combo(self._tool, [(tool.name, tool.id) for tool in options.tools], none_label="Nenhuma")
        self._execution = QComboBox()
        fill_combo(self._execution, self._execution_items(options), none_label="Nenhuma")
        self._scope = QLineEdit()
        self._scope.setPlaceholderText("Alvos e limites autorizados")
        self._environment = QLineEdit()
        self._environment.setPlaceholderText("Host, VM de laboratório, container")
        self._body = QPlainTextEdit(BODY_TEMPLATE)
        self._body.setFont(monospace_font())
        self._preview = SafeMarkdownView()
        tabs = QTabWidget()
        tabs.addTab(self._body, "Markdown")
        tabs.addTab(self._preview, "Pré-visualização")
        tabs.currentChanged.connect(self._refresh_preview)
        buttons, self._accept = dialog_buttons("Criar relatório")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self._title.textChanged.connect(lambda text: self._accept.setEnabled(bool(text.strip())))
        self._accept.setEnabled(False)
        form = QFormLayout()
        form.addRow("Título", self._title)
        form.addRow("Ferramenta", self._tool)
        form.addRow("Execução", self._execution)
        form.addRow("Escopo", self._scope)
        form.addRow("Ambiente", self._environment)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(tabs, 1)
        layout.addWidget(buttons)

    def draft(self) -> ReportDraft:
        return ReportDraft(
            title=self._title.text().strip(),
            body=self._body.toPlainText(),
            tool_id=cast("int | None", current_data(self._tool)),
            execution_id=cast("int | None", current_data(self._execution)),
            scope=self._scope.text().strip(),
            environment=self._environment.text().strip(),
        )

    def _refresh_preview(self, index: int) -> None:
        if index == 1:
            self._preview.show_markdown(self._body.toPlainText())

    @staticmethod
    def _execution_items(options: ReportFormOptions) -> Sequence[tuple[str, object]]:
        return [
            (
                f"#{record.id} {options.tool_names.get(record.tool_id, '')} "
                f"{format_datetime(record.started_at)} ({STATUS_LABELS[record.status]})",
                record.id,
            )
            for record in options.executions
        ]
