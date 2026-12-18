from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ThemePalette:
    background: str = "#0F0C0D"
    sidebar: str = "#161112"
    card: str = "#1E1718"
    surface: str = "#161112"
    border: str = "#35272A"
    accent: str = "#E5141F"
    on_accent: str = "#FFFFFF"
    info: str = "#C9D1DB"
    success: str = "#36B37E"
    warning: str = "#E6A23C"
    critical: str = "#FF7A6B"
    text: str = "#F4EFEF"
    text_secondary: str = "#B5A8AA"
    text_disabled: str = "#75686A"
    console: str = "#0A0808"
    selection: str = "#4A151A"


DARK_PALETTE = ThemePalette()
