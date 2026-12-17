from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ThemePalette:
    background: str = "#10151D"
    sidebar: str = "#151D28"
    card: str = "#1B2634"
    surface: str = "#151D28"
    border: str = "#243246"
    accent: str = "#36A3FF"
    success: str = "#36B37E"
    warning: str = "#E6A23C"
    critical: str = "#E05252"
    text: str = "#E8EEF5"
    text_secondary: str = "#9BAABD"
    text_disabled: str = "#5C6B7E"
    console: str = "#0C1016"
    selection: str = "#1F3A57"


DARK_PALETTE = ThemePalette()
