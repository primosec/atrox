from __future__ import annotations

import os
import shlex
import time
from collections.abc import Callable

import typer
from rich.console import Group
from rich.panel import Panel
from rich.text import Text
from typer.core import TyperGroup
from typer.exceptions import TyperException

from atrox import APP_NAME, __version__
from atrox.domain.errors import AtroxError
from atrox.presentation.cli.console import console, print_error, print_muted, print_success, print_warning
from atrox.presentation.cli.context import CliState
from atrox.presentation.cli.errors import CANCELLED, ExitCode, report, report_error, report_unexpected
from atrox.presentation.cli.formatters.common import build_table, titled_panel

PROG_NAME = "atrox"
PROMPT = "[title]atrox[/title] [muted]>[/muted] "
SECONDS_PER_MINUTE = 60
HELP_LIMIT = 100
QUOTE_CHARACTERS = "\"'"

EXIT_WORDS = frozenset({"sair", "exit", "quit"})
HELP_WORDS = frozenset({"ajuda", "help", "menu", "?"})
LOCK_WORDS = frozenset({"bloquear", "lock"})
CLEAR_WORDS = frozenset({"limpar", "clear"})

BUILTIN_COMMANDS: tuple[tuple[str, str], ...] = (
    ("ajuda", "Exibe este menu. Use '<comando> --help' para detalhes de cada comando."),
    ("bloquear", "Bloqueia a sessão. A senha será exigida para continuar."),
    ("limpar", "Limpa a tela."),
    ("sair", "Encerra a sessão e fecha o banco de dados. Ctrl+D (Linux) ou Ctrl+Z e Enter (Windows) também encerram."),
)


class InteractiveConsole:
    def __init__(
        self,
        state: CliState,
        command: TyperGroup,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._state = state
        self._command = command
        self._clock = clock
        self._last_activity = clock()

    def run(self) -> int:
        console.print(_banner())
        if not self._open_session():
            return ExitCode.AUTHENTICATION
        self._print_menu()
        self._last_activity = self._clock()
        while (line := self._read_line()) is not None:
            self._enforce_idle_lock()
            if not self._handle(line):
                break
            self._last_activity = self._clock()
        print_muted("Sessão encerrada.")
        return ExitCode.SUCCESS

    def _open_session(self) -> bool:
        try:
            container = self._state.container()
            if not container.auth.is_initialized:
                print_warning("O ATROX ainda não foi configurado. Use o comando 'init' para definir a senha de acesso.")
                return True
            self._state.authenticated()
        except typer.Abort:
            report(CANCELLED)
            return False
        except AtroxError as error:
            report_error(error)
            return False
        except Exception as error:
            report_unexpected(error)
            return False
        print_success("Sessão autenticada.")
        return True

    def _read_line(self) -> str | None:
        try:
            return console.input(PROMPT)
        except EOFError:
            console.print()
            return None
        except KeyboardInterrupt:
            console.print()
            return ""

    def _handle(self, line: str) -> bool:
        text = line.strip()
        keyword = text.lower()
        if not text:
            return True
        if keyword in EXIT_WORDS:
            return False
        if keyword in HELP_WORDS:
            self._print_menu()
        elif keyword in CLEAR_WORDS:
            console.clear()
        elif keyword in LOCK_WORDS:
            self._lock()
        elif self._unlocked():
            self._dispatch(text)
        return True

    def _lock(self) -> None:
        if self._state.is_locked:
            print_muted("A sessão já está bloqueada.")
        elif self._guarded(self._state.lock):
            self._announce_lock("Sessão bloqueada. Informe a senha para continuar.")
        else:
            print_muted("Não há sessão autenticada para bloquear.")

    def _announce_lock(self, message: str) -> None:
        console.clear()
        print_warning(message)

    def _unlocked(self) -> bool:
        if not self._state.is_locked:
            return True
        return self._guarded(self._authenticate)

    def _authenticate(self) -> bool:
        self._state.authenticated()
        return True

    def _enforce_idle_lock(self) -> None:
        limit = self._idle_limit_seconds()
        if limit <= 0 or self._clock() - self._last_activity < limit:
            return
        if self._guarded(self._state.lock):
            self._announce_lock("Sessão bloqueada por inatividade. Informe a senha para continuar.")

    def _idle_limit_seconds(self) -> float:
        if not self._state.is_authenticated or self._state.is_locked:
            return 0
        try:
            minutes = self._state.container().settings_store.load().security.idle_lock_minutes
        except AtroxError:
            return 0
        return float(minutes * SECONDS_PER_MINUTE)

    def _dispatch(self, text: str) -> None:
        try:
            tokens = split_command_line(text)
        except ValueError:
            print_error("Comando inválido: verifique as aspas.")
            return
        if tokens and tokens[0] == PROG_NAME:
            tokens = tokens[1:]
        if not tokens:
            return
        try:
            self._command.main(args=tokens, prog_name=PROG_NAME, standalone_mode=False, obj=self._state)
        except TyperException as error:
            print_error(f"Uso inválido: {error.format_message()}", "Digite 'ajuda' ou '<comando> --help'.")
        except typer.Abort:
            report(CANCELLED)
        except Exception as error:
            report_unexpected(error)

    def _guarded(self, action: Callable[[], bool]) -> bool:
        try:
            return action()
        except typer.Abort:
            report(CANCELLED)
        except AtroxError as error:
            report_error(error)
        return False

    def _print_menu(self) -> None:
        table = build_table("Comando", "Descrição", title="Comandos disponíveis")
        for name in sorted(self._command.commands):
            help_text = self._command.commands[name].get_short_help_str(limit=HELP_LIMIT)
            table.add_row(Text(name, style="accent"), Text(help_text))
        for name, description in BUILTIN_COMMANDS:
            table.add_row(Text(name, style="title"), Text(description, style="muted"))
        console.print(table)


def split_command_line(text: str, *, posix: bool = os.name != "nt") -> list[str]:
    if posix:
        return shlex.split(text)
    return [_unquote(token) for token in shlex.split(text, posix=False)]


def _unquote(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in QUOTE_CHARACTERS:
        return token[1:-1]
    return token


def _banner() -> Panel:
    body = Group(
        Text(f"{APP_NAME} {__version__}", style="title"),
        Text("Central local de operações de Cybersecurity", style="muted"),
        Text("Digite 'ajuda' para ver os comandos e 'sair' para encerrar.", style="muted"),
    )
    return titled_panel(body, "Console interativo")
