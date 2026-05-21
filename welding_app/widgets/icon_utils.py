from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_logo_scaled_cache: dict[tuple[str, int], QPixmap] = {}


def app_logo_pixmap(path: Path, height: int) -> QPixmap:
    """加载预处理的 ``logo_app.png``，按高度缩放（内存缓存，无运行时裁切）。"""
    if height <= 0 or not path.is_file():
        return QPixmap()

    key = (str(path.resolve()), height)
    hit = _logo_scaled_cache.get(key)
    if hit is not None and not hit.isNull():
        return hit

    pix = QPixmap(str(path))
    if pix.isNull():
        return QPixmap()

    scaled = pix.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)
    _logo_scaled_cache[key] = scaled
    return scaled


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
