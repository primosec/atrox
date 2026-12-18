from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from atrox.application.common import CancellationSource
from atrox.application.dto import ExecutionPlan
from atrox.domain.entities import ExecutionRecord
from atrox.domain.value_objects import ResultStatus
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.feedback import describe_error
from atrox.presentation.gui.pages.terminal.output import OutputChunk, ReportingSink
from atrox.presentation.gui.presenters.execution_plan import command_line
from atrox.presentation.gui.presenters.execution_result import RESULT_TITLE
from atrox.presentation.gui.presenters.labels import STATUS_LABELS
from atrox.presentation.gui.theme import Level, level_color, monospace_font, status_level
from atrox.presentation.gui.widgets.banner import Banner
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.console_view import ConsoleView
from atrox.presentation.gui.widgets.pill import Pill
from atrox.presentation.gui.widgets.result_view import ResultView
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button
from atrox.presentation.gui.workers import ProgressReporter

HOST_SESSION_WARNING = (
    "Sessão no host: o processo roda diretamente neste computador, com as permissões do seu usuário e sem "
    "isolamento de sistema de arquivos ou de rede. O console não é um ambiente isolado."
)


class ExecutionSessionView(QWidget):
    state_changed = Signal()

    def __init__(self, context: GuiContext, plan: ExecutionPlan, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._plan = plan
        self._cancel = CancellationSource()
        self._running = False
        self._record: ExecutionRecord | None = None
        self._console = ConsoleView()
        self._state = Pill("Preparando", Level.NEUTRAL)
        self._status = QLabel("Aguardando início.")
        self._status.setWordWrap(True)
        self._stop = make_button("Interromper", self.stop, variant=ButtonVariant.DANGER)
        self._result = ResultView()
        self._result_card = Card(RESULT_TITLE)
        self._result_card.add_widget(self._result)
        self._result_card.setVisible(False)
        self._build_layout()

    @property
    def title(self) -> str:
        return self._plan.tool.name

    @property
    def running(self) -> bool:
        return self._running

    @property
    def record(self) -> ExecutionRecord | None:
        return self._record

    @property
    def console(self) -> ConsoleView:
        return self._console

    @property
    def result_view(self) -> ResultView:
        return self._result

    @property
    def result_visible(self) -> bool:
        return self._result_card.isVisibleTo(self)

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._state.set_state("Em execução", Level.ACCENT)
        self._set_status("Processo em execução.", Level.ACCENT)
        self._stop.setEnabled(True)
        plan, cancel, executions = self._plan, self._cancel, self._context.container.executions

        def execute(report: ProgressReporter) -> ExecutionRecord:
            return executions.execute(plan, confirmed=True, sink=ReportingSink(report), cancel=cancel)

        self._context.tasks.run_with_progress(
            execute,
            on_progress=self._on_output,
            on_success=self._on_finished,
            on_error=self._on_failed,
        )
        self.state_changed.emit()

    def stop(self) -> None:
        if not self._running:
            return
        self._cancel.cancel()
        self._stop.setEnabled(False)
        self._set_status("Interrupção solicitada. Encerrando o processo e seus filhos.", Level.WARNING)

    def _build_layout(self) -> None:
        profile = self._plan.profile
        on_host = profile is not None and profile.runs_on_host
        environment = Pill(
            f"Ambiente: {profile.isolation.label if profile else 'indefinido'}",
            Level.WARNING if on_host else Level.ACCENT,
        )
        title = QLabel(self._plan.tool.name)
        title.setObjectName("SectionTitle")
        header = QHBoxLayout()
        header.addWidget(title)
        header.addWidget(environment)
        header.addWidget(self._state)
        header.addStretch(1)
        command = QLabel(command_line(self._plan))
        command.setFont(monospace_font())
        command.setWordWrap(True)
        command.setProperty("role", "secondary")
        buttons = QHBoxLayout()
        buttons.addWidget(self._stop)
        buttons.addWidget(make_button("Limpar", self._console.clear))
        buttons.addWidget(make_button("Copiar saída", self._copy_output))
        buttons.addWidget(make_button("Exportar log", self._export_log))
        buttons.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 10, 8, 8)
        layout.setSpacing(8)
        layout.addLayout(header)
        if on_host:
            layout.addWidget(Banner(HOST_SESSION_WARNING, Level.CRITICAL))
        layout.addWidget(command)
        layout.addWidget(self._console, 1)
        layout.addLayout(buttons)
        layout.addWidget(self._status)
        layout.addWidget(self._result_card)

    def _on_output(self, payload: object) -> None:
        if isinstance(payload, OutputChunk):
            self._console.append(payload.stream, payload.text)

    def _on_finished(self, record: ExecutionRecord) -> None:
        self._running = False
        self._record = record
        self._stop.setEnabled(False)
        level = status_level(record.status)
        self._state.set_state(STATUS_LABELS[record.status], level)
        exit_code = "indisponível" if record.exit_code is None else str(record.exit_code)
        log = str(record.log_path) if record.log_path else "não gerado"
        self._set_status(f"{STATUS_LABELS[record.status]}. Código de saída: {exit_code}. Log: {log}", level)
        self._result.show_record(record)
        self._result_card.setVisible(record.result_status is not ResultStatus.NOT_DECLARED)
        self.state_changed.emit()

    def _on_failed(self, error: BaseException) -> None:
        self._running = False
        self._stop.setEnabled(False)
        self._state.set_state("Não executada", Level.CRITICAL)
        self._set_status(describe_error(error), Level.CRITICAL)
        self.state_changed.emit()

    def _set_status(self, text: str, level: Level) -> None:
        self._status.setText(text)
        self._status.setStyleSheet(f"color: {level_color(level)};")

    def _copy_output(self) -> None:
        QGuiApplication.clipboard().setText(self._console.visible_text())

    def _export_log(self) -> None:
        suggested = f"atrox-{self._plan.tool.name.lower().replace(' ', '-')}.log"
        destination, _ = QFileDialog.getSaveFileName(self, "Exportar log da sessão", suggested, "Log (*.log *.txt)")
        if not destination:
            return
        content = self._console.visible_text()
        target = Path(destination)
        self._context.tasks.run(
            lambda: target.write_text(content, encoding="utf-8"),
            on_success=lambda _: self._set_status(f"Log exportado para {target}", Level.SUCCESS),
        )
