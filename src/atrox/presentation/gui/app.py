from __future__ import annotations

import sys
from collections.abc import Callable, Sequence

from PySide6.QtWidgets import QApplication

from atrox import APP_ID, APP_NAME, __version__
from atrox.bootstrap.container import Container, build_container
from atrox.domain.errors import AtroxError
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.exception_hook import install_exception_hook
from atrox.presentation.gui.feedback import ErrorPresenter, show_error
from atrox.presentation.gui.main_window import SHUTDOWN_WAIT_MS, MainWindow
from atrox.presentation.gui.navigation import AppEvents
from atrox.presentation.gui.startup import StartupFlow
from atrox.presentation.gui.theme import apply_theme
from atrox.presentation.gui.workers import TaskRunner

ContainerFactory = Callable[[], Container]
STARTUP_FAILURE_TITLE = "Falha ao iniciar o ATROX"


def create_application(argv: Sequence[str] | None = None) -> QApplication:
    existing = QApplication.instance()
    application = existing if isinstance(existing, QApplication) else QApplication(list(argv or sys.argv))
    application.setApplicationName(APP_ID)
    application.setApplicationDisplayName(APP_NAME)
    application.setApplicationVersion(__version__)
    application.setDesktopFileName(APP_ID)
    apply_theme(application)
    return application


def create_context(container: Container) -> GuiContext:
    errors = ErrorPresenter()
    return GuiContext(container=container, tasks=TaskRunner(errors), events=AppEvents(), errors=errors)


def run_application(container_factory: ContainerFactory, argv: Sequence[str] | None = None) -> int:
    application = create_application(argv)
    try:
        container = container_factory()
    except (AtroxError, OSError) as error:
        show_error(None, error, STARTUP_FAILURE_TITLE)
        return 1
    install_exception_hook()
    context = create_context(container)
    try:
        if not StartupFlow(context).authenticate():
            return 0
        window = MainWindow(context)
        window.show()
        return application.exec()
    finally:
        context.tasks.wait_for_done(SHUTDOWN_WAIT_MS)
        container.shutdown()


def main() -> int:
    return run_application(build_container)


if __name__ == "__main__":
    sys.exit(main())
