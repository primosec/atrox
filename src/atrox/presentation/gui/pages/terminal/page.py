from __future__ import annotations

from PySide6.QtWidgets import QStackedWidget, QTabWidget, QWidget

from atrox.application.dto import ExecutionPlan
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.confirm import ask_confirmation
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.terminal.session_view import ExecutionSessionView
from atrox.presentation.gui.widgets.development_notice import DevelopmentNotice
from atrox.presentation.gui.widgets.empty_state import EmptyState

INTERACTIVE_SHELL_NOTICE = (
    "Shell interativo com PTY ainda não está disponível. Nesta versão o console exibe apenas processos "
    "iniciados pelo executor controlado, com saída em tempo real e stdout e stderr separados."
)


class TerminalPage(Page):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(
            context,
            "Terminal",
            "Console de processos do executor controlado. O console não é um ambiente isolado.",
            parent,
        )
        self._tabs = QTabWidget()
        self._tabs.setTabsClosable(True)
        self._tabs.tabCloseRequested.connect(self._close_tab)
        self._empty = EmptyState(
            "Nenhuma sessão de console",
            "Execute uma ferramenta revisada a partir do catálogo. A saída aparece aqui em tempo real.",
        )
        self._stack = QStackedWidget()
        self._stack.addWidget(self._empty)
        self._stack.addWidget(self._tabs)
        self._sequence = 0
        self.content.addWidget(self._stack, 1)
        self.content.addWidget(DevelopmentNotice("Shell interativo", INTERACTIVE_SHELL_NOTICE))
        context.events.execution_approved.connect(self.start_execution)

    def sessions(self) -> list[ExecutionSessionView]:
        widgets = (self._tabs.widget(index) for index in range(self._tabs.count()))
        return [widget for widget in widgets if isinstance(widget, ExecutionSessionView)]

    def running_count(self) -> int:
        return sum(1 for session in self.sessions() if session.running)

    def stop_all(self) -> None:
        for session in self.sessions():
            session.stop()

    def start_execution(self, plan: object) -> None:
        if not isinstance(plan, ExecutionPlan):
            return
        self._sequence += 1
        session = ExecutionSessionView(self.context, plan)
        index = self._tabs.addTab(session, f"{plan.tool.name} #{self._sequence}")
        self._tabs.setCurrentIndex(index)
        self._stack.setCurrentWidget(self._tabs)
        session.start()

    def _close_tab(self, index: int) -> None:
        session = self._tabs.widget(index)
        if isinstance(session, ExecutionSessionView) and session.running:
            confirmed = ask_confirmation(
                self,
                "Sessão em execução",
                "O processo ainda está em execução. Interromper o processo antes de fechar a sessão?",
                confirm_text="Interromper",
                destructive=True,
            )
            if confirmed:
                session.stop()
            return
        self._tabs.removeTab(index)
        if session is not None:
            session.deleteLater()
        if self._tabs.count() == 0:
            self._stack.setCurrentWidget(self._empty)
