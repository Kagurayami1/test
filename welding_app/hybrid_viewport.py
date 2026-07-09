from collections.abc import Callable

from welding_app.qt_runtime import configure_qt_runtime_paths

configure_qt_runtime_paths()

from PySide6.QtCore import QObject, QPoint, QPointF, QRect
from PySide6.QtGui import QRegion
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QWidget


def collect_hybrid_overlay_rects(root: QObject, bounds: QRect) -> list[QRect]:
    """Collect QML items that must remain above the embedded QWidget viewport.

    QML opts an item into this cross-renderer contract with a boolean
    ``hybridViewportOverlay`` property. The coordinator only understands item
    geometry; it does not depend on toolbar, menu, or telemetry semantics.
    """
    rects: list[QRect] = []
    for item in root.findChildren(QObject):
        if not bool(item.property("hybridViewportOverlay")):
            continue

        try:
            width = int(round(float(item.property("width") or 0)))
            height = int(round(float(item.property("height") or 0)))
            point = item.mapToItem(root, QPointF(0, 0))
            margin = int(round(float(item.property("hybridViewportOverlayMargin") or 0)))
        except (AttributeError, TypeError, ValueError):
            continue

        if width <= 0 or height <= 0:
            continue
        rect = QRect(
            int(round(point.x())) - margin,
            int(round(point.y())) - margin,
            width + margin * 2,
            height + margin * 2,
        ).intersected(bounds)
        if rect.isValid() and not rect.isEmpty():
            rects.append(rect)
    return rects


def build_simulation_view_mask(
    view_rect: QRect,
    bounds: QRect,
    overlay_rects: list[QRect] | None = None,
) -> QRegion:
    """Show the live GL viewport while cutting holes for registered QML overlays."""
    local_bounds = QRect(0, 0, view_rect.width(), view_rect.height())
    region = QRegion(local_bounds)
    for rect in overlay_rects or []:
        local_rect = QRect(rect)
        local_rect.translate(-view_rect.left(), -view_rect.top())
        region = region.subtracted(QRegion(local_rect.intersected(local_bounds)))
    return region


class HybridViewportCoordinator:
    """Synchronize a QML host item with a sibling QWidget/OpenGL viewport."""

    def __init__(
        self,
        *,
        quick: QQuickWidget,
        simulation_view: QWidget,
        is_viewport_active: Callable[[], bool],
        viewport_object_name: str = "simulationViewportHost",
    ) -> None:
        self._quick = quick
        self._simulation_view = simulation_view
        self._is_viewport_active = is_viewport_active
        self._viewport_object_name = viewport_object_name
        self._last_view_rect = QRect()
        self._last_overlay_rects: list[QRect] = []
        self._attached = False

    def sync(self) -> None:
        rect = self._resolve_viewport_rect()
        if rect is None:
            self.detach()
            return

        overlay_rects = self._qml_overlay_rects()
        geometry_changed = rect != self._last_view_rect
        overlays_changed = overlay_rects != self._last_overlay_rects
        self._attached = True
        if geometry_changed:
            self._simulation_view.setGeometry(rect)
        self._simulation_view.show()
        if hasattr(self._simulation_view, "set_viewport_rendering_enabled"):
            self._simulation_view.set_viewport_rendering_enabled(True)
        self._quick.clearMask()
        if geometry_changed or overlays_changed:
            self._apply_simulation_mask(rect, overlay_rects)
        self._quick.lower()
        self._simulation_view.raise_()
        self._last_view_rect = rect
        self._last_overlay_rects = overlay_rects

    def detach(self) -> None:
        if not self._attached and self._last_view_rect.isEmpty():
            return
        if hasattr(self._simulation_view, "set_viewport_rendering_enabled"):
            self._simulation_view.set_viewport_rendering_enabled(False)
        self._simulation_view.hide()
        self._quick.clearMask()
        self._simulation_view.clearMask()
        gl_widget = getattr(self._simulation_view, "gl_widget", None)
        if gl_widget is not None:
            gl_widget.clearMask()
        self._last_view_rect = QRect()
        self._last_overlay_rects = []
        self._attached = False

    def _apply_simulation_mask(self, view_rect: QRect, overlay_rects: list[QRect]) -> None:
        mask = build_simulation_view_mask(view_rect, self._quick.rect(), overlay_rects)
        self._simulation_view.setMask(mask)
        gl_widget = getattr(self._simulation_view, "gl_widget", None)
        if gl_widget is not None:
            gl_widget.setMask(mask.translated(QPoint(0, 0)))

    @property
    def attached(self) -> bool:
        return self._attached

    @property
    def last_view_rect(self) -> QRect:
        return QRect(self._last_view_rect)

    def _resolve_viewport_rect(self) -> QRect | None:
        root = self._quick.rootObject()
        if root is None or not self._is_viewport_active():
            return None

        host = root.findChild(QObject, self._viewport_object_name)
        if host is None:
            return None

        width = int(float(host.property("width") or 0))
        height = int(float(host.property("height") or 0))
        if width <= 2 or height <= 2:
            return None

        try:
            point = host.mapToItem(root, QPointF(0, 0))
        except (AttributeError, TypeError, ValueError):
            return None

        rect = QRect(int(point.x()), int(point.y()), width, height)
        rect = rect.intersected(self._quick.rect())
        if rect.width() <= 2 or rect.height() <= 2:
            return None
        return rect

    def _qml_overlay_rects(self) -> list[QRect]:
        root = self._quick.rootObject()
        if root is None:
            return []
        return collect_hybrid_overlay_rects(root, self._quick.rect())
