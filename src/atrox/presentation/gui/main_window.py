from __future__ import annotations

import sys

from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from atrox.application.session import SessionState
from atrox.application.settings import AppSettings
from atrox.domain.ports import DatabaseInfo
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.confirm import ask_confirmation
from atrox.presentation.gui.navigation import NAVIGATION, PageKey
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.registry import build_pages
from atrox.presentation.gui.pages.terminal import TerminalPage
from atrox.presentation.gui.session_controller import SessionController
from atrox.presentation.gui.session_guard import IdleGuard
from atrox.presentation.gui.theme import app_icon
from atrox.presentation.gui.widgets.lock_screen import LockScreen
from atrox.presentation.gui.widgets.sidebar import Sidebar
from atrox.presentation.gui.widgets.top_bar import TopBar

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

WINDOW_TITLE = "ATROX"
LOCKED_TITLE = "ATROX: sessão bloqueada"
MINIMUM_SIZE = (1100, 700)
INITIAL_SIZE = (1440, 900)
SHUTDOWN_WAIT_MS = 5_000


class MainWindow(QMainWindow):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._current = PageKey.DASHBOARD
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowIcon(app_icon())
        self.setMinimumSize(*MINIMUM_SIZE)
        self.resize(*INITIAL_SIZE)
        self._pages = build_pages(context)
        self._sidebar = Sidebar(NAVIGATION)
        self._top_bar = TopBar()
        self._stack = QStackedWidget()
        for page in self._pages.values():
            self._stack.addWidget(page)
        self._lock_screen = LockScreen()
        self._workspace = self._build_workspace()
        self._root = QStackedWidget()
        self._root.addWidget(self._workspace)
        self._root.addWidget(self._lock_screen)
        self.setCentralWidget(self._root)
        self._session = SessionController(context, self)
        self._idle = IdleGuard(self)
        self._connect_signals()
        QShortcut(QKeySequence("Ctrl+L"), self, self.lock)
        application = QApplication.instance()
        if application is not None:
            self._idle.install(application)
        self.navigate(PageKey.DASHBOARD)
        self._load_environment()

    @property
    def current_page(self) -> PageKey:
        return self._current

    @property
    def is_locked(self) -> bool:
        return self._root.currentWidget() is self._lock_screen

    @property
    def lock_screen(self) -> LockScreen:
        return self._lock_screen

    @property
    def workspace(self) -> QWidget:
        return self._workspace

    @property
    def idle_guard(self) -> IdleGuard:
        return self._idle

    @property
    def top_bar(self) -> TopBar:
        return self._top_bar

    def page(self, key: PageKey) -> Page:
        return self._pages[key]

    def navigate(self, key: object) -> None:
        if not isinstance(key, PageKey):
            return
        self._current = key
        self._sidebar.select(key)
        page = self._pages[key]
        self._stack.setCurrentWidget(page)
        page.on_activated()

    def lock(self) -> None:
        if self.is_locked:
            return
        self._close_dialogs()
        self._context.errors.mute(True)
        self._idle.suspend()
        self._root.setCurrentWidget(self._lock_screen)
        self._workspace.setVisible(False)
        self._lock_screen.reset()
        self._top_bar.set_session_state(SessionState.LOCKED)
        self.setWindowTitle(LOCKED_TITLE)
        self._session.lock()

    @override
    def closeEvent(self, event: QCloseEvent) -> None:
        terminal = self._terminal()
        running = terminal.running_count()
        if running and not self._confirm_close(running):
            event.ignore()
            return
        terminal.stop_all()
        application = QApplication.instance()
        if application is not None:
            self._idle.uninstall(application)
        self._context.tasks.wait_for_done(SHUTDOWN_WAIT_MS)
        event.accept()

    def _build_workspace(self) -> QWidget:
        main_area = QWidget()
        main_layout = QVBoxLayout(main_area)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        main_layout.addWidget(self._top_bar)
        main_layout.addWidget(self._stack, 1)
        workspace = QWidget()
        layout = QHBoxLayout(workspace)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._sidebar)
        layout.addWidget(main_area, 1)
        return workspace

    def _connect_signals(self) -> None:
        events = self._context.events
        self._sidebar.navigated.connect(self.navigate)
        self._top_bar.search_submitted.connect(self._search)
        self._top_bar.lock_requested.connect(self.lock)
        events.navigation_requested.connect(self.navigate)
        events.directories_requested.connect(lambda: self.navigate(PageKey.TOOLS))
        events.execution_approved.connect(lambda _: self.navigate(PageKey.TERMINAL))
        events.settings_changed.connect(self._apply_settings)
        events.data_changed.connect(self._reload)
        self._idle.idle.connect(self.lock)
        self._lock_screen.unlock_requested.connect(self._session.unlock)
        self._lock_screen.quit_requested.connect(self.close)
        self._session.unlocked.connect(self._on_unlocked)
        self._session.unlock_failed.connect(self._on_unlock_failed)
        self._session.lockout_started.connect(self._on_lockout)

    def _load_environment(self) -> None:
        container = self._context.container

        def load_info() -> DatabaseInfo:
            return container.session.database.info()

        self._context.tasks.run(
            load_info,
            on_success=lambda info: self._top_bar.set_encryption(info.encryption),
            on_error=lambda _: self._top_bar.set_encryption_unknown(),
        )
        self._context.tasks.run(container.settings.current, on_success=self._apply_settings)

    def _apply_settings(self, settings: object) -> None:
        if isinstance(settings, AppSettings):
            self._idle.set_timeout_minutes(settings.security.idle_lock_minutes)

    def _search(self, text: str) -> None:
        self._context.events.tool_search_requested.emit(text)
        self.navigate(PageKey.TOOLS)

    def _reload(self) -> None:
        self._load_environment()
        self._pages[self._current].on_activated()

    def _on_unlocked(self) -> None:
        self._workspace.setVisible(True)
        self._root.setCurrentWidget(self._workspace)
        self._lock_screen.reset()
        self._context.errors.mute(False)
        self._top_bar.set_session_state(SessionState.ACTIVE)
        self.setWindowTitle(WINDOW_TITLE)
        self._idle.resume()
        self._pages[self._current].on_activated()

    def _on_unlock_failed(self, message: str) -> None:
        self._lock_screen.set_busy(False)
        self._lock_screen.show_error(message)

    def _on_lockout(self, seconds: int) -> None:
        self._lock_screen.set_busy(False)
        self._lock_screen.start_lockout(seconds)

    def _close_dialogs(self) -> None:
        for dialog in self.findChildren(QDialog):
            if dialog.isVisible():
                dialog.reject()

    def _terminal(self) -> TerminalPage:
        terminal = self._pages[PageKey.TERMINAL]
        if isinstance(terminal, TerminalPage):
            return terminal
        raise TypeError(PageKey.TERMINAL.value)

    def _confirm_close(self, running: int) -> bool:
        return ask_confirmation(
            self,
            "Execuções em andamento",
            f"Há {running} execução(ões) em andamento. Encerrar o ATROX interrompe os processos. Continuar?",
            confirm_text="Encerrar",
            destructive=True,
        )
