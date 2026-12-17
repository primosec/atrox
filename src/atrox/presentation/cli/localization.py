from __future__ import annotations

from typer import rich_utils

from atrox.presentation.cli.console import ACCENT_COLOR, CRITICAL_COLOR, MUTED_COLOR, SUCCESS_COLOR, WARNING_COLOR

HELP_LABELS: dict[str, str] = {
    "ARGUMENTS_PANEL_TITLE": "Argumentos",
    "OPTIONS_PANEL_TITLE": "Opções",
    "COMMANDS_PANEL_TITLE": "Comandos",
    "ERRORS_PANEL_TITLE": "Erro",
    "ABORTED_TEXT": "Operação cancelada.",
    "RICH_HELP": "Use [bold]'{command_path} {help_option}'[/] para ver a ajuda.",
    "DEFAULT_STRING": "[padrão: {}]",
    "REQUIRED_LONG_STRING": "[obrigatório]",
    "DEPRECATED_STRING": "(obsoleto) ",
}

HELP_STYLES: dict[str, str] = {
    "STYLE_OPTION": f"bold {ACCENT_COLOR}",
    "STYLE_SWITCH": f"bold {SUCCESS_COLOR}",
    "STYLE_NEGATIVE_OPTION": f"bold {WARNING_COLOR}",
    "STYLE_NEGATIVE_SWITCH": f"bold {WARNING_COLOR}",
    "STYLE_TYPES": WARNING_COLOR,
    "STYLE_USAGE": ACCENT_COLOR,
    "STYLE_HELPTEXT": MUTED_COLOR,
    "STYLE_OPTION_DEFAULT": MUTED_COLOR,
    "STYLE_REQUIRED_SHORT": CRITICAL_COLOR,
    "STYLE_REQUIRED_LONG": CRITICAL_COLOR,
    "STYLE_COMMANDS_TABLE_FIRST_COLUMN": f"bold {ACCENT_COLOR}",
    "STYLE_ERRORS_PANEL_BORDER": CRITICAL_COLOR,
    "STYLE_ABORTED": CRITICAL_COLOR,
}


def apply_help_localization() -> None:
    for name, value in {**HELP_LABELS, **HELP_STYLES}.items():
        if hasattr(rich_utils, name):
            setattr(rich_utils, name, value)
