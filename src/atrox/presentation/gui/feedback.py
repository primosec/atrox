from __future__ import annotations

import logging

from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from atrox.domain.errors import AtroxError

LOGGER = logging.getLogger("atrox.gui")
UNEXPECTED_ERROR_MESSAGE = "Ocorreu um erro inesperado. Os detalhes técnicos foram registrados no log do aplicativo."
DEFAULT_ERROR_TITLE = "Operação não concluída"


def describe_error(error: BaseException) -> str:
    if isinstance(error, AtroxError):
        return str(error) or DEFAULT_ERROR_TITLE
    if isinstance(error, PermissionError):
        return "Permissão negada pelo sistema operacional."
    if isinstance(error, FileNotFoundError):
        return "Arquivo ou diretório não encontrado."
    if isinstance(error, OSError):
        return f"Falha de entrada e saída: {error.strerror or 'erro desconhecido'}"
    LOGGER.error("Erro inesperado na interface", exc_info=error)
    return UNEXPECTED_ERROR_MESSAGE


def show_error(parent: QWidget | None, error: BaseException, title: str = DEFAULT_ERROR_TITLE) -> None:
    QMessageBox.critical(parent, title, describe_error(error))


def show_info(parent: QWidget | None, title: str, message: str) -> None:
    QMessageBox.information(parent, title, message)


def show_warning(parent: QWidget | None, title: str, message: str) -> None:
    QMessageBox.warning(parent, title, message)


class ErrorPresenter:
    def __init__(self) -> None:
        self._muted = False

    @property
    def muted(self) -> bool:
        return self._muted

    def mute(self, muted: bool) -> None:
        self._muted = muted

    def __call__(self, error: BaseException) -> None:
        message = describe_error(error)
        if self._muted:
            LOGGER.warning("Falha em tarefa com a sessão bloqueada: %s", message)
            return
        QMessageBox.critical(QApplication.activeWindow(), DEFAULT_ERROR_TITLE, message)
