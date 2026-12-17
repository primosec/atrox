from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from pathlib import PurePath

from rich import box
from rich.console import RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from atrox.domain.value_objects import ExecutionStatus, RiskLevel
from atrox.presentation.cli.sanitizer import sanitize

EMPTY_VALUE = "-"
DATETIME_FORMAT = "%d/%m/%Y %H:%M:%S"

_RISK_LABELS: dict[RiskLevel, str] = {
    RiskLevel.UNKNOWN: "Desconhecido",
    RiskLevel.LOW: "Baixo",
    RiskLevel.MEDIUM: "Médio",
    RiskLevel.HIGH: "Alto",
    RiskLevel.CRITICAL: "Crítico",
}

_STATUS_LABELS: dict[ExecutionStatus, tuple[str, str]] = {
    ExecutionStatus.RUNNING: ("Em execução", "accent"),
    ExecutionStatus.SUCCEEDED: ("Concluída", "success"),
    ExecutionStatus.FAILED: ("Falhou", "critical"),
    ExecutionStatus.CANCELLED: ("Cancelada", "warning"),
    ExecutionStatus.TIMED_OUT: ("Tempo esgotado", "warning"),
    ExecutionStatus.REJECTED: ("Recusada", "critical"),
}

_BYTE_UNITS: tuple[str, ...] = ("B", "KiB", "MiB", "GiB", "TiB")


def plain(value: object, style: str = "") -> Text:
    if value is None or value == "":
        return Text(EMPTY_VALUE, style="muted")
    return Text(sanitize(str(value)), style=style)


def path_text(value: PurePath | None) -> Text:
    return plain(str(value) if value is not None else None)


def format_datetime(value: datetime | None) -> str:
    if value is None:
        return EMPTY_VALUE
    return value.astimezone().strftime(DATETIME_FORMAT)


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return EMPTY_VALUE
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, remainder = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes:02d}m {remainder:02d}s"
    return f"{minutes}m {remainder:02d}s"


def format_bytes(size: int) -> str:
    value = float(size)
    for unit in _BYTE_UNITS:
        if value < 1_024 or unit == _BYTE_UNITS[-1]:
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1_024
    return f"{size} B"


def yes_no(value: bool | None) -> Text:
    if value is None:
        return Text("Não verificado", style="muted")
    return Text("Sim", style="success") if value else Text("Não", style="muted")


def availability(value: bool, *, missing_style: str = "warning") -> Text:
    return Text("Disponível", style="success") if value else Text("Indisponível", style=missing_style)


def risk_text(level: RiskLevel) -> Text:
    return Text(_RISK_LABELS[level], style=f"risk.{level.value}")


def status_text(status: ExecutionStatus) -> Text:
    label, style = _STATUS_LABELS[status]
    return Text(label, style=style)


def joined(values: Iterable[str], separator: str = ", ") -> Text:
    items = [sanitize(value) for value in values]
    return plain(separator.join(sorted(items)) if items else None)


def build_table(*columns: str, title: str | None = None) -> Table:
    table = Table(
        box=box.SIMPLE_HEAD,
        header_style="accent",
        title=title,
        title_style="title",
        title_justify="left",
        pad_edge=False,
    )
    for column in columns:
        table.add_column(column, overflow="fold")
    return table


def key_value_table(rows: Iterable[tuple[str, RenderableType]]) -> Table:
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="label", no_wrap=True)
    grid.add_column(overflow="fold")
    for label, value in rows:
        grid.add_row(label, value)
    return grid


def titled_panel(body: RenderableType, title: str, border_style: str = "accent") -> Panel:
    return Panel(body, title=Text(title, style="title"), title_align="left", border_style=border_style, expand=False)


def bullet_list(items: Iterable[str], style: str) -> Text:
    text = Text()
    for index, item in enumerate(items):
        if index:
            text.append("\n")
        text.append(f"- {sanitize(item)}", style=style)
    return text
