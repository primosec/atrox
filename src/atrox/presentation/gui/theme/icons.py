from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from atrox.presentation.gui.theme.resources import read_binary_resource

APP_ICON_FILE = "atrox.svg"
ICON_SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)


def render_svg(data: bytes, size: int) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(data))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    return pixmap


def app_logo(size: int) -> QPixmap:
    return render_svg(read_binary_resource("icons", APP_ICON_FILE), size)


def app_icon() -> QIcon:
    data = read_binary_resource("icons", APP_ICON_FILE)
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(render_svg(data, size))
    return icon
