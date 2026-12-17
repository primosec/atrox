from __future__ import annotations

import re
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Protocol

from atrox.domain.errors import DomainValidationError, HypervisorOperationError, HypervisorUnavailableError
from atrox.domain.ports import EnvironmentProvider
from atrox.infrastructure.process.environment import MinimalEnvironmentProvider
from atrox.infrastructure.process.spawn import CompletedCommand, run_captured

VIRSH_TIMEOUT_SECONDS = 20.0
MAX_ERROR_LENGTH = 400
C_LOCALE: dict[str, str] = {"LC_ALL": "C", "LANG": "C"}
_CONNECTION_URI_PATTERN = re.compile(
    r"qemu(\+(unix|ssh|tls|tcp|libssh|libssh2))?://"
    r"([A-Za-z0-9._-]+@)?([A-Za-z0-9.-]+|\[[0-9A-Fa-f:.]+\])?(:[0-9]{1,5})?"
    r"/(system|session)"
)
_OBJECT_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")


class CommandRunner(Protocol):
    def __call__(
        self, argv: Sequence[str], environment: Mapping[str, str], timeout_seconds: float
    ) -> CompletedCommand: ...


ExecutableLocator = Callable[[str, str], str | None]


def locate_on_path(program: str, search_path: str) -> str | None:
    return shutil.which(program, path=search_path) if search_path else None


class VirshClient:
    def __init__(
        self,
        runner: CommandRunner = run_captured,
        locator: ExecutableLocator = locate_on_path,
        environment: EnvironmentProvider | None = None,
    ) -> None:
        self._runner = runner
        self._locator = locator
        self._environment = environment or MinimalEnvironmentProvider()

    @property
    def installed(self) -> bool:
        return self._executable() is not None

    def locate(self, program: str) -> Path | None:
        found = self._locator(program, self._search_path())
        if found is None or not Path(found).is_absolute():
            return None
        return Path(found)

    def run(self, connection_uri: str, *arguments: str) -> str:
        result = self._execute(connection_uri, arguments)
        if result.exit_code != 0:
            raise HypervisorOperationError(failure_message(arguments, result.stderr))
        return result.stdout

    def succeeds(self, connection_uri: str, *arguments: str) -> bool:
        try:
            return self._execute(connection_uri, arguments).exit_code == 0
        except (HypervisorOperationError, DomainValidationError):
            return False

    def _execute(self, connection_uri: str, arguments: tuple[str, ...]) -> CompletedCommand:
        validate_connection_uri(connection_uri)
        executable = self._executable()
        if executable is None:
            raise HypervisorUnavailableError("O cliente virsh (libvirt) não foi encontrado no PATH")
        argv = (str(executable), "-c", connection_uri, *arguments)
        try:
            return self._runner(argv, self._command_environment(), VIRSH_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as error:
            raise HypervisorOperationError("Tempo limite excedido ao consultar o libvirt") from error
        except OSError as error:
            raise HypervisorOperationError(f"Falha ao executar o virsh: {error.strerror or error}") from error

    def _executable(self) -> Path | None:
        return self.locate("virsh")

    def _command_environment(self) -> dict[str, str]:
        return {**self._environment.minimal_environment(), **C_LOCALE}

    def _search_path(self) -> str:
        environment = self._environment.minimal_environment()
        return next((value for name, value in environment.items() if name.upper() == "PATH"), "")


def validate_connection_uri(connection_uri: str) -> None:
    if not _CONNECTION_URI_PATTERN.fullmatch(connection_uri):
        raise DomainValidationError(f"URI de conexão libvirt inválida: {connection_uri!r}")


def validate_object_name(name: str, label: str) -> str:
    if not _OBJECT_NAME_PATTERN.fullmatch(name):
        raise DomainValidationError(f"Nome de {label} inválido: {name!r}")
    return name


def failure_message(arguments: tuple[str, ...], stderr: str) -> str:
    command = arguments[0] if arguments else "virsh"
    detail = " ".join(stderr.split())[:MAX_ERROR_LENGTH] or "sem detalhes"
    return f"O comando virsh {command} falhou: {detail}"
