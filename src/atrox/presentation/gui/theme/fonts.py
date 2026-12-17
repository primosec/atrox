from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase

MONOSPACE_FAMILIES: tuple[str, ...] = ("JetBrains Mono", "Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Monospace")
DEFAULT_POINT_SIZE = 10


def monospace_font(point_size: int = DEFAULT_POINT_SIZE) -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setFamilies([*MONOSPACE_FAMILIES, font.family()])
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setPointSize(point_size)
    return font


def interface_font(point_size: int = DEFAULT_POINT_SIZE) -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
    font.setPointSize(point_size)
    return font
