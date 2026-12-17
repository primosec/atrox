from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from installer.console import Console
from installer.errors import UserAbortedError

MAX_ATTEMPTS = 5
AFFIRMATIVE_ANSWERS = frozenset({"s", "sim", "y", "yes"})
NEGATIVE_ANSWERS = frozenset({"n", "nao", "não", "no"})

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class MenuOption(Generic[T]):
    value: T
    label: str
    detail: str = ""


class Prompter:
    def __init__(self, console: Console, *, interactive: bool, reader: Callable[[str], str] = input) -> None:
        self._console = console
        self._interactive = interactive
        self._reader = reader

    @property
    def interactive(self) -> bool:
        return self._interactive

    def choose(self, question: str, options: Sequence[MenuOption[T]], default: T) -> T:
        default_number = self._default_number(options, default)
        self._render_menu(question, options, default_number)
        if not self._interactive:
            self._console.info(f"Modo não interativo: usando a opção {default_number}.")
            return default
        for _ in range(MAX_ATTEMPTS):
            answer = self._ask(f"  Escolha [1-{len(options)}] (Enter = {default_number}): ").strip()
            if not answer:
                return default
            selected = _parse_menu_number(answer, len(options))
            if selected is not None:
                return options[selected - 1].value
            self._console.warning(f"Opção inválida: informe um número entre 1 e {len(options)}.")
        raise UserAbortedError("Número máximo de tentativas excedido.")

    def confirm(self, question: str, *, default: bool) -> bool:
        if not self._interactive:
            return default
        suffix = "[S/n]" if default else "[s/N]"
        for _ in range(MAX_ATTEMPTS):
            answer = self._ask(f"  {question} {suffix}: ").strip().lower()
            if not answer:
                return default
            if answer in AFFIRMATIVE_ANSWERS:
                return True
            if answer in NEGATIVE_ANSWERS:
                return False
            self._console.warning("Responda com s (sim) ou n (não).")
        raise UserAbortedError("Número máximo de tentativas excedido.")

    def require_phrase(self, question: str, phrase: str) -> bool:
        if not self._interactive:
            return False
        answer = self._ask(f"  {question}: ")
        return answer.strip() == phrase

    def _render_menu(self, question: str, options: Sequence[MenuOption[T]], default_number: int) -> None:
        self._console.heading(question)
        for number, option in enumerate(options, start=1):
            marker = " [padrão]" if number == default_number else ""
            self._console.info(f"[{number}] {option.label}{marker}")
            if option.detail:
                self._console.info(f"    {option.detail}")

    def _ask(self, prompt: str) -> str:
        try:
            return self._reader(prompt)
        except EOFError as error:
            raise UserAbortedError("Entrada encerrada antes da resposta.") from error

    @staticmethod
    def _default_number(options: Sequence[MenuOption[T]], default: T) -> int:
        for number, option in enumerate(options, start=1):
            if option.value == default:
                return number
        raise ValueError("A opção padrão precisa estar entre as opções do menu")


def _parse_menu_number(answer: str, option_count: int) -> int | None:
    if not answer.isdecimal():
        return None
    number = int(answer)
    return number if 1 <= number <= option_count else None
