from __future__ import annotations

import shlex
import sys


class ArgumentSyntaxError(ValueError):
    pass


UNBALANCED_QUOTES_MESSAGE = "Os argumentos possuem aspas sem fechamento"


def split_arguments(text: str, *, windows: bool | None = None) -> tuple[str, ...]:
    use_windows_rules = sys.platform == "win32" if windows is None else windows
    if use_windows_rules:
        return _split_windows(text)
    try:
        return tuple(shlex.split(text, comments=False, posix=True))
    except ValueError as error:
        raise ArgumentSyntaxError(UNBALANCED_QUOTES_MESSAGE) from error


def join_for_display(arguments: tuple[str, ...]) -> str:
    return shlex.join(arguments)


def _split_windows(text: str) -> tuple[str, ...]:
    tokens: list[str] = []
    current: list[str] = []
    quoted = False
    pending = False
    for char in text:
        if char == '"':
            quoted = not quoted
            pending = True
        elif char.isspace() and not quoted:
            if pending:
                tokens.append("".join(current))
            current = []
            pending = False
        else:
            current.append(char)
            pending = True
    if quoted:
        raise ArgumentSyntaxError(UNBALANCED_QUOTES_MESSAGE)
    if pending:
        tokens.append("".join(current))
    return tuple(tokens)
