from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from typing import TextIO

RULE_WIDTH = 64

_RESET = "\033[0m"
_BOLD = "\033[1m"
_CYAN = "\033[36m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_RED = "\033[31m"


class Console:
    def __init__(
        self,
        stream: TextIO | None = None,
        error_stream: TextIO | None = None,
        *,
        colors: bool | None = None,
    ) -> None:
        self._stream = stream or sys.stdout
        self._error_stream = error_stream or sys.stderr
        self._colors = _supports_colors(self._stream) if colors is None else colors

    def line(self, text: str = "") -> None:
        print(text, file=self._stream, flush=True)

    def rule(self) -> None:
        self.line("=" * RULE_WIDTH)

    def heading(self, text: str) -> None:
        self.line()
        self.line(self._paint(text, _BOLD + _CYAN))

    def info(self, text: str) -> None:
        self.line(f"  {text}")

    def success(self, text: str) -> None:
        self.line(self._paint(f"[ok] {text}", _GREEN))

    def warning(self, text: str) -> None:
        self.line(self._paint(f"[aviso] {text}", _YELLOW))

    def error(self, text: str) -> None:
        print(self._paint(f"[erro] {text}", _RED + _BOLD), file=self._error_stream, flush=True)

    def hint(self, text: str) -> None:
        print(f"       {text}", file=self._error_stream, flush=True)

    def key_values(self, rows: Sequence[tuple[str, str]]) -> None:
        width = max((len(key) for key, _ in rows), default=0)
        for key, value in rows:
            self.line(f"  {key.ljust(width)}  {value}")

    def banner(self, version: str) -> None:
        self.rule()
        self.line(self._paint(f" ATROX {version} | Instalador e inicializador", _BOLD))
        self.line(" Central local de operações de Cybersecurity")
        self.rule()

    def _paint(self, text: str, style: str) -> str:
        if not self._colors:
            return text
        return f"{style}{text}{_RESET}"


def _supports_colors(stream: TextIO) -> bool:
    if "NO_COLOR" in os.environ or os.name == "nt":
        return False
    return stream.isatty()
