from __future__ import annotations

from enum import IntEnum
from typing import ClassVar


class ExitCode(IntEnum):
    SUCCESS = 0
    FAILURE = 1
    USAGE = 2
    ELEVATED = 3
    UNSUPPORTED = 4
    INCOMPLETE = 5
    ABORTED = 130


class InstallerError(Exception):
    exit_code: ClassVar[ExitCode] = ExitCode.FAILURE

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class ElevatedPrivilegesError(InstallerError):
    exit_code = ExitCode.ELEVATED

    def __init__(self) -> None:
        super().__init__(
            "O ATROX nunca é executado com privilégios elevados (root ou Administrador).",
            "Execute novamente como usuário comum. Pacotes do sistema devem ser instalados à parte, "
            "pelo gerenciador de pacotes.",
        )


class UnsupportedPlatformError(InstallerError):
    exit_code = ExitCode.UNSUPPORTED


class IncompleteInstallationError(InstallerError):
    exit_code = ExitCode.INCOMPLETE


class CorruptedStateError(InstallerError):
    pass


class CommandFailedError(InstallerError):
    pass


class UserAbortedError(InstallerError):
    exit_code = ExitCode.ABORTED

    def __init__(self, message: str = "Operação cancelada pelo usuário.") -> None:
        super().__init__(message)
