from __future__ import annotations

import typer

from atrox.presentation.cli.console import console
from atrox.presentation.cli.sanitizer import sanitize

AFFIRMATIVE_ANSWERS = frozenset({"s", "sim", "y", "yes"})
END_OF_TEXT_MARKER = "."


def ask_password(label: str = "Senha do ATROX") -> str:
    password: str = typer.prompt(label, hide_input=True, show_default=False)
    return password


def ask_new_password() -> tuple[str, str]:
    password = ask_password("Nova senha")
    confirmation = ask_password("Confirme a nova senha")
    return password, confirmation


def ask_text(label: str, default: str = "") -> str:
    answer: str = typer.prompt(label, default=default, show_default=bool(default))
    return answer.strip()


def confirm(question: str) -> bool:
    answer: str = typer.prompt(f"{question} [s/N]", default="", show_default=False)
    return answer.strip().lower() in AFFIRMATIVE_ANSWERS


def confirm_by_typing(expected: str, instruction: str) -> bool:
    console.print(sanitize(instruction), style="warning", markup=False)
    answer: str = typer.prompt("Confirmação", default="", show_default=False)
    return answer.strip() == expected.strip()


def ask_multiline(instruction: str) -> str:
    console.print(sanitize(instruction), style="muted", markup=False)
    lines: list[str] = []
    while True:
        try:
            line = console.input()
        except EOFError:
            break
        if line.strip() == END_OF_TEXT_MARKER:
            break
        lines.append(line)
    return "\n".join(lines)
