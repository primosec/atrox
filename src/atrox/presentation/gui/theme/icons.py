from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap

from atrox.presentation.gui.theme.resources import read_binary_resource

APP_ICON_FILE = "atrox.png"
ICON_SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)


def load_logo() -> QPixmap:
    pixmap = QPixmap()
    pixmap.loadFromData(read_binary_resource("icons", APP_ICON_FILE))
    return pixmap


def scale_logo(logo: QPixmap, size: int) -> QPixmap:
    return logo.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def app_logo(size: int) -> QPixmap:
    return scale_logo(load_logo(), size)


def app_icon() -> QIcon:
    logo = load_logo()
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(scale_logo(logo, size))
    return icon
