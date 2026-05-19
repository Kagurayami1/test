from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def themed_svg_icon(path: Path, size: QSize, color: str = "#d9f2ff") -> QIcon:
    """Render an SVG as a single-color icon for the dark industrial theme."""
    pixmap = QPixmap(size)
    pixmap.fill(Qt.GlobalColor.transparent)

    renderer = QSvgRenderer(str(path))
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()

    painter = QPainter(pixmap)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), QColor(color))
    painter.end()
    return QIcon(pixmap)
