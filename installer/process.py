from __future__ import annotations

import os
import shlex
import signal
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

from installer.errors import CommandFailedError

PROBE_TIMEOUT_SECONDS = 120

CommandArgument = str | Path


class CommandRunner:
    def run(
        self,
        arguments: Sequence[CommandArgument],
        *,
        cwd: Path,
        env: Mapping[str, str] | None = None,
    ) -> None:
        exit_code = self.call(arguments, cwd=cwd, env=env)
        if exit_code != 0:
            raise CommandFailedError(
                f"O comando terminou com código {exit_code}: {display_command(arguments)}",
                "Verifique a saída acima, corrija a causa e execute novamente.",
            )

    def call(
        self,
        arguments: Sequence[CommandArgument],
        *,
        cwd: Path,
        env: Mapping[str, str] | None = None,
    ) -> int:
        command = _normalize(arguments)
        try:
            completed = subprocess.run(command, cwd=cwd, env=_environment(env), check=False)
        except OSError as error:
            raise CommandFailedError(f"Não foi possível iniciar {command[0]}: {error.strerror or error}") from error
        return completed.returncode

    def delegate(self, arguments: Sequence[CommandArgument], *, cwd: Path) -> int:
        command = _normalize(arguments)
        try:
            process = subprocess.Popen(command, cwd=cwd)
        except OSError as error:
            raise CommandFailedError(f"Não foi possível iniciar {command[0]}: {error.strerror or error}") from error
        previous_handler = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            return process.wait()
        finally:
            signal.signal(signal.SIGINT, previous_handler)

    def capture(self, arguments: Sequence[CommandArgument], *, cwd: Path) -> str | None:
        try:
            completed = subprocess.run(
                _normalize(arguments),
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=PROBE_TIMEOUT_SECONDS,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        return completed.stdout if completed.returncode == 0 else None

    def succeeds(self, arguments: Sequence[CommandArgument], *, cwd: Path) -> bool:
        return self.capture(arguments, cwd=cwd) is not None


def display_command(arguments: Sequence[CommandArgument]) -> str:
    return shlex.join(_normalize(arguments))


def _normalize(arguments: Sequence[CommandArgument]) -> list[str]:
    if not arguments:
        raise ValueError("Comando vazio")
    return [str(argument) for argument in arguments]


def _environment(overrides: Mapping[str, str] | None) -> dict[str, str] | None:
    if overrides is None:
        return None
    return {**os.environ, **overrides}
