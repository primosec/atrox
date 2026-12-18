from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import IntEnum

from atrox.domain.errors import (
    AccountLockedError,
    AtroxError,
    AuthenticationError,
    BackupError,
    ConfigurationError,
    ConfirmationRequiredError,
    DatabaseError,
    DomainValidationError,
    DuplicateEntityError,
    EntityNotFoundError,
    ExecutionBlockedError,
    HypervisorOperationError,
    HypervisorUnavailableError,
    InvalidCredentialsError,
    ScaffoldError,
    VaultAlreadyInitializedError,
    VaultNotInitializedError,
    WeakPasswordError,
)
from atrox.presentation.cli.console import print_error
from atrox.presentation.cli.sanitizer import sanitize

LOGGER_NAME = "atrox.cli"

logger = logging.getLogger(LOGGER_NAME)
logger.addHandler(logging.NullHandler())


class ExitCode(IntEnum):
    SUCCESS = 0
    FAILURE = 1
    INVALID_INPUT = 2
    AUTHENTICATION = 3
    NOT_FOUND = 4
    CONFLICT = 5
    BLOCKED = 6
    DECLINED = 7
    CONFIGURATION = 8
    STORAGE = 9
    VIRTUALIZATION = 10
    INTERRUPTED = 130


@dataclass(frozen=True, slots=True)
class ErrorView:
    message: str
    exit_code: ExitCode
    hint: str = ""


UNEXPECTED_ERROR = ErrorView(
    "Ocorreu uma falha inesperada. Os detalhes técnicos foram registrados no log do ATROX.",
    ExitCode.FAILURE,
)
INTERRUPTED = ErrorView("Operação interrompida pelo usuário.", ExitCode.INTERRUPTED)
CANCELLED = ErrorView("Operação cancelada.", ExitCode.DECLINED)


def describe_error(error: AtroxError) -> ErrorView:
    return (
        _describe_authentication(error)
        or _describe_validation(error)
        or _describe_operation(error)
        or ErrorView(_message(error), ExitCode.FAILURE)
    )


def report_error(error: AtroxError) -> ExitCode:
    return report(describe_error(error))


def report_unexpected(error: BaseException) -> ExitCode:
    logger.error("Falha inesperada no CLI", exc_info=error)
    return report(UNEXPECTED_ERROR)


def report(view: ErrorView) -> ExitCode:
    print_error(view.message, view.hint)
    return view.exit_code


def _describe_authentication(error: AtroxError) -> ErrorView | None:
    if isinstance(error, AccountLockedError):
        return ErrorView(
            f"Acesso bloqueado temporariamente. Tente novamente em {error.retry_after_seconds} segundos.",
            ExitCode.AUTHENTICATION,
        )
    if isinstance(error, InvalidCredentialsError):
        return ErrorView("Credenciais inválidas.", ExitCode.AUTHENTICATION)
    if isinstance(error, VaultNotInitializedError):
        return ErrorView(
            "O ATROX ainda não foi configurado.",
            ExitCode.AUTHENTICATION,
            "Execute 'atrox init' para definir a senha de acesso.",
        )
    if isinstance(error, VaultAlreadyInitializedError):
        return ErrorView(
            "O ATROX já foi configurado.",
            ExitCode.CONFLICT,
            "Para trocar a senha, use 'atrox passwd'.",
        )
    if isinstance(error, AuthenticationError):
        return ErrorView(_message(error), ExitCode.AUTHENTICATION)
    return None


def _describe_validation(error: AtroxError) -> ErrorView | None:
    if isinstance(error, WeakPasswordError):
        return ErrorView(f"Senha recusada: {_message(error)}", ExitCode.INVALID_INPUT)
    if isinstance(error, DomainValidationError):
        return ErrorView(_message(error), ExitCode.INVALID_INPUT)
    if isinstance(error, EntityNotFoundError):
        return ErrorView(_message(error), ExitCode.NOT_FOUND)
    if isinstance(error, DuplicateEntityError):
        return ErrorView(_message(error), ExitCode.CONFLICT)
    if isinstance(error, ConfigurationError):
        return ErrorView(
            f"Configuração inválida: {_message(error)}",
            ExitCode.CONFIGURATION,
            "Use 'atrox config show' para consultar as chaves e os valores atuais.",
        )
    return None


def _describe_operation(error: AtroxError) -> ErrorView | None:
    if isinstance(error, ExecutionBlockedError):
        reasons = "\n".join(f"- {sanitize(reason)}" for reason in error.reasons)
        return ErrorView(f"Operação bloqueada pelas políticas do ATROX:\n{reasons}", ExitCode.BLOCKED)
    if isinstance(error, ConfirmationRequiredError):
        return ErrorView(_message(error), ExitCode.DECLINED)
    if isinstance(error, (DatabaseError, BackupError, ScaffoldError)):
        return ErrorView(_message(error), ExitCode.STORAGE)
    if isinstance(error, (HypervisorUnavailableError, HypervisorOperationError)):
        return ErrorView(_message(error), ExitCode.VIRTUALIZATION)
    return None


def _message(error: AtroxError) -> str:
    text = sanitize(str(error)).strip()
    if not text:
        return "Operação não concluída."
    return text if text.endswith((".", ":")) else f"{text}."
