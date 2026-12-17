from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLabel, QListWidget, QProgressBar, QTabWidget, QWidget

from atrox.application.common import PausableCancellationSource
from atrox.application.dto import ScanReport
from atrox.domain.entities import PathSkipped, ScanFailed, ScanWarning
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.feedback import describe_error
from atrox.presentation.gui.pages.tools.scan_counters import ScanCounters, is_scan_event
from atrox.presentation.gui.presenters.labels import SKIP_REASON_LABELS
from atrox.presentation.gui.theme import DARK_PALETTE
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button

MAX_LISTED_ITEMS = 1_000


class ScanPanel(Card):
    finished = Signal(object)

    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__("Reindexação", parent)
        self._context = context
        self._control: PausableCancellationSource | None = None
        self._counters = ScanCounters()
        self._start = make_button("Reindexar", self.start, variant=ButtonVariant.PRIMARY)
        self._pause = make_button("Pausar", self._toggle_pause)
        self._cancel = make_button("Cancelar", self._cancel_scan, variant=ButtonVariant.DANGER)
        self._progress = QProgressBar()
        self._progress.setTextVisible(False)
        self._progress.setRange(0, 1)
        self._status = QLabel("Nenhuma varredura em andamento.")
        self._status.setProperty("role", "secondary")
        self._status.setWordWrap(True)
        self._counter_labels: dict[str, QLabel] = {}
        self._skipped = QListWidget()
        self._failures = QListWidget()
        self._warnings = QListWidget()
        self._build_layout()
        self._update_buttons()

    @property
    def running(self) -> bool:
        return self._control is not None

    def start(self) -> None:
        if self._control is not None:
            return
        control = PausableCancellationSource()
        self._control = control
        self._counters = ScanCounters()
        self._skipped.clear()
        self._failures.clear()
        self._warnings.clear()
        self._render_counters()
        self._progress.setRange(0, 0)
        self._status.setText("Varredura em andamento. Nenhum arquivo é executado.")
        self._update_buttons()
        scanner = self._context.container.scanner
        self._context.tasks.run_with_progress(
            lambda report: scanner.scan(control, report),
            on_progress=self._on_event,
            on_success=self._on_finished,
            on_error=self._on_error,
        )

    def _build_layout(self) -> None:
        buttons = QHBoxLayout()
        for button in (self._start, self._pause, self._cancel):
            buttons.addWidget(button)
        buttons.addStretch(1)
        counters = QFormLayout()
        for label, _ in self._counters.rows():
            value = QLabel("0")
            self._counter_labels[label] = value
            caption = QLabel(label)
            caption.setProperty("role", "secondary")
            counters.addRow(caption, value)
        lists = QTabWidget()
        lists.addTab(self._skipped, "Itens ignorados")
        lists.addTab(self._failures, "Falhas")
        lists.addTab(self._warnings, "Avisos do manifesto")
        self.body.addLayout(buttons)
        self.add_widget(self._progress)
        self.add_widget(self._status)
        self.body.addLayout(counters)
        self.add_widget(lists, 1)

    def _on_event(self, payload: object) -> None:
        if not is_scan_event(payload):
            return
        self._counters.register(payload)
        self._render_counters()
        if isinstance(payload, PathSkipped) and self._skipped.count() < MAX_LISTED_ITEMS:
            self._skipped.addItem(f"{SKIP_REASON_LABELS.get(payload.reason, payload.reason.value)}: {payload.path}")
        if isinstance(payload, ScanFailed) and self._failures.count() < MAX_LISTED_ITEMS:
            self._failures.addItem(f"{payload.path}: {payload.message}")
            self._failures.item(self._failures.count() - 1).setForeground(QColor(DARK_PALETTE.critical))
        if isinstance(payload, ScanWarning) and self._warnings.count() < MAX_LISTED_ITEMS:
            self._warnings.addItem(f"{payload.path}: {payload.message}")
            self._warnings.item(self._warnings.count() - 1).setForeground(QColor(DARK_PALETTE.warning))

    def _render_counters(self) -> None:
        for label, value in self._counters.rows():
            self._counter_labels[label].setText(str(value))

    def _on_finished(self, report: ScanReport) -> None:
        self._finish()
        state = "cancelada" if report.cancelled else "concluída"
        self._status.setText(
            f"Varredura {state}: {report.created} novas, {report.updated} atualizadas, "
            f"{report.content_changed} com conteúdo alterado, {len(report.failures)} falhas, "
            f"{len(report.warnings)} avisos em {report.directories} diretórios."
        )
        self.finished.emit(report)

    def _on_error(self, error: BaseException) -> None:
        self._finish()
        self._status.setText(f"A varredura falhou: {describe_error(error)}")

    def _finish(self) -> None:
        self._control = None
        self._progress.setRange(0, 1)
        self._progress.setValue(1)
        self._update_buttons()

    def _toggle_pause(self) -> None:
        if self._control is None:
            return
        if self._control.paused:
            self._control.resume()
            self._status.setText("Varredura retomada.")
        else:
            self._control.pause()
            self._status.setText("Varredura pausada.")
        self._update_buttons()

    def _cancel_scan(self) -> None:
        if self._control is not None:
            self._control.cancel()
            self._status.setText("Cancelando a varredura.")

    def _update_buttons(self) -> None:
        running = self._control is not None
        self._start.setEnabled(not running)
        self._pause.setEnabled(running)
        self._cancel.setEnabled(running)
        self._pause.setText("Retomar" if running and self._control is not None and self._control.paused else "Pausar")
