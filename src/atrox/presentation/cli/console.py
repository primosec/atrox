from __future__ import annotations

from rich.console import Console
from rich.text import Text
from rich.theme import Theme

from atrox.presentation.cli.sanitizer import sanitize

ACCENT_COLOR = "#FF3B45"
INFO_COLOR = "#C9D1DB"
SUCCESS_COLOR = "#36B37E"
WARNING_COLOR = "#E6A23C"
CRITICAL_COLOR = "#FF7A6B"
MUTED_COLOR = "#B5A8AA"

THEME = Theme(
    {
        "accent": ACCENT_COLOR,
        "title": f"bold {ACCENT_COLOR}",
        "info": INFO_COLOR,
        "success": SUCCESS_COLOR,
        "warning": WARNING_COLOR,
        "critical": f"bold {CRITICAL_COLOR}",
        "muted": MUTED_COLOR,
        "label": MUTED_COLOR,
        "stderr": CRITICAL_COLOR,
        "risk.unknown": MUTED_COLOR,
        "risk.low": SUCCESS_COLOR,
        "risk.medium": WARNING_COLOR,
        "risk.high": CRITICAL_COLOR,
        "risk.critical": f"bold {CRITICAL_COLOR}",
    }
)

console = Console(theme=THEME, highlight=False)
error_console = Console(theme=THEME, highlight=False, stderr=True)


def print_success(message: str) -> None:
    console.print(Text(sanitize(message), style="success"))


def print_info(message: str) -> None:
    console.print(Text(sanitize(message), style="info"))


def print_muted(message: str) -> None:
    console.print(Text(sanitize(message), style="muted"))


def print_warning(message: str) -> None:
    error_console.print(Text(sanitize(message), style="warning"))


def print_error(message: str, hint: str = "") -> None:
    error_console.print(Text(sanitize(message), style="critical"))
    if hint:
        error_console.print(Text(sanitize(hint), style="muted"))
