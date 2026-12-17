from __future__ import annotations

import re
from pathlib import Path

import pytest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

from atrox.presentation.gui.theme import DARK_PALETTE, app_icon, app_logo, build_palette, load_stylesheet

pytestmark = pytest.mark.gui

GUI_ROOT = Path(__file__).resolve().parents[4] / "src" / "atrox" / "presentation" / "gui"
EMOJI_PATTERN = re.compile("[\U0001f300-\U0001faff\u2600-\u27bf]")
LONG_DASH = "\u2014"


def test_stylesheet_is_packaged_with_spec_palette() -> None:
    stylesheet = load_stylesheet()

    for color in ("#10151D", "#151D28", "#1B2634", "#36A3FF", "#36B37E", "#E6A23C", "#E05252", "#E8EEF5", "#9BAABD"):
        assert color in stylesheet
    assert "QFrame#Sidebar" in stylesheet


def test_palette_uses_dark_background() -> None:
    palette = build_palette()

    assert palette.color(QPalette.ColorRole.Window).name().upper() == DARK_PALETTE.background.upper()
    assert palette.color(QPalette.ColorRole.Highlight).name().upper() == DARK_PALETTE.accent.upper()


def test_application_theme_is_applied(qt_application: QApplication) -> None:
    assert "QFrame#Card" in qt_application.styleSheet()
    window_color = qt_application.palette().color(QPalette.ColorRole.Window).name().upper()
    assert window_color == DARK_PALETTE.background.upper()


def test_icon_renders_from_svg_resource() -> None:
    assert not app_icon().isNull()
    assert app_logo(32).width() == 32


def test_gui_sources_have_no_comments_emojis_or_long_dashes() -> None:
    sources = [*GUI_ROOT.rglob("*.py"), *GUI_ROOT.rglob("*.qss")]
    offenders = []
    for source in sources:
        text = source.read_text(encoding="utf-8")
        if LONG_DASH in text or EMOJI_PATTERN.search(text):
            offenders.append(source.name)
        if source.suffix == ".py" and re.search(r"^\s*#", text, re.MULTILINE):
            offenders.append(source.name)
    assert offenders == []
