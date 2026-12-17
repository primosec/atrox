from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from atrox.presentation.gui.theme.fonts import interface_font
from atrox.presentation.gui.theme.icons import app_icon
from atrox.presentation.gui.theme.palette import DARK_PALETTE, ThemePalette
from atrox.presentation.gui.theme.resources import read_text_resource

DARK_STYLESHEET = "dark.qss"
QT_STYLE = "Fusion"


def load_stylesheet(name: str = DARK_STYLESHEET) -> str:
    return read_text_resource("styles", name)


def build_palette(colors: ThemePalette = DARK_PALETTE) -> QPalette:
    palette = QPalette()
    roles: dict[QPalette.ColorRole, str] = {
        QPalette.ColorRole.Window: colors.background,
        QPalette.ColorRole.WindowText: colors.text,
        QPalette.ColorRole.Base: colors.surface,
        QPalette.ColorRole.AlternateBase: colors.card,
        QPalette.ColorRole.Text: colors.text,
        QPalette.ColorRole.Button: colors.card,
        QPalette.ColorRole.ButtonText: colors.text,
        QPalette.ColorRole.Highlight: colors.accent,
        QPalette.ColorRole.HighlightedText: colors.background,
        QPalette.ColorRole.ToolTipBase: colors.card,
        QPalette.ColorRole.ToolTipText: colors.text,
        QPalette.ColorRole.PlaceholderText: colors.text_secondary,
        QPalette.ColorRole.Link: colors.accent,
        QPalette.ColorRole.BrightText: colors.critical,
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(colors.text_disabled))
    return palette


def apply_theme(application: QApplication) -> None:
    application.setStyle(QT_STYLE)
    application.setPalette(build_palette())
    application.setFont(interface_font())
    application.setStyleSheet(load_stylesheet())
    application.setWindowIcon(app_icon())
