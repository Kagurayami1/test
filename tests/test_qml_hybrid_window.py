from __future__ import annotations

from PySide6.QtCore import QPoint, QRect

from welding_app.hybrid_viewport import (
    HybridViewportCoordinator,
    build_qml_overlay_mask,
    collect_hybrid_overlay_rects,
)


class _FakeQuick:
    def __init__(self, root) -> None:
        self._root = root

    def rootObject(self):
        return self._root


class _FakeRoot:
    def __init__(self, items) -> None:
        self._items = items

    def findChildren(self, _type):
        return self._items


class _FakeOverlayItem:
    def __init__(
        self,
        *,
        active: bool,
        x: int,
        y: int,
        width: int,
        height: int,
        margin: int = 0,
    ) -> None:
        self._properties = {
            "hybridViewportOverlay": active,
            "hybridViewportOverlayMargin": margin,
            "width": width,
            "height": height,
        }
        self._point = QPoint(x, y)

    def property(self, name: str):
        return self._properties.get(name)

    def mapToItem(self, _root, point):
        return self._point + QPoint(int(point.x()), int(point.y()))


class _FakeLayer:
    def __init__(self, *, bounds: QRect, raise_log: list[str], name: str) -> None:
        self._bounds = bounds
        self._mask = None
        self._raise_log = raise_log
        self._name = name
        self.geometry = QRect()
        self.visible = False
        self.rendering_enabled = False
        self.update_count = 0

    def rect(self) -> QRect:
        return QRect(self._bounds)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        self.geometry = QRect(rect)

    def setMask(self, mask) -> None:  # noqa: N802
        self._mask = mask

    def clearMask(self) -> None:  # noqa: N802
        self._mask = None

    def show(self) -> None:
        self.visible = True

    def hide(self) -> None:
        self.visible = False

    def raise_(self) -> None:
        self._raise_log.append(self._name)

    def update(self) -> None:
        self.update_count += 1

    def set_viewport_rendering_enabled(self, enabled: bool) -> None:
        self.rendering_enabled = enabled


def test_collect_hybrid_overlay_rects_uses_registered_item_geometry() -> None:
    bounds = QRect(0, 0, 1280, 720)
    root = _FakeRoot(
        [
            _FakeOverlayItem(active=True, x=505, y=88, width=120, height=185, margin=2),
            _FakeOverlayItem(active=False, x=10, y=10, width=20, height=20),
            _FakeOverlayItem(active=True, x=1275, y=715, width=20, height=20),
        ]
    )

    overlays = collect_hybrid_overlay_rects(root, bounds)

    assert overlays == [QRect(503, 86, 124, 189), QRect(1275, 715, 5, 5)]


def test_qml_overlay_mask_exposes_gl_and_keeps_registered_overlays() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)
    overlays = [
        QRect(335, 105, 210, 180),
        QRect(475, 105, 330, 100),
        QRect(885, 105, 60, 60),
        QRect(615, 412, 330, 68),
    ]

    mask = build_qml_overlay_mask(viewport, bounds, overlays)

    assert mask.contains(QPoint(15, 15))
    assert not mask.contains(QPoint(610, 300))
    assert mask.contains(QPoint(350, 120))
    assert mask.contains(QPoint(630, 440))


def test_qml_overlay_mask_keeps_registered_toolbar_dropdown() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)
    dropdown = QRect(505, 88, 120, 185)

    mask = build_qml_overlay_mask(viewport, bounds, [dropdown])

    assert mask.contains(QPoint(520, 100))
    assert not mask.contains(QPoint(640, 300))


def test_hybrid_coordinator_reports_all_registered_overlay_rects() -> None:
    root = _FakeRoot(
        [_FakeOverlayItem(active=True, x=505, y=88, width=120, height=185, margin=2)]
    )
    coordinator = object.__new__(HybridViewportCoordinator)
    coordinator._quick = _FakeQuick(root)
    coordinator._quick.rect = lambda: QRect(0, 0, 1280, 720)

    rects = coordinator._qml_overlay_rects()

    assert rects == [QRect(503, 86, 124, 189)]


def test_hybrid_coordinator_keeps_simulation_below_masked_qml_overlays() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)
    overlay = QRect(335, 105, 180, 193)
    raise_log: list[str] = []
    quick = _FakeLayer(bounds=bounds, raise_log=raise_log, name="qml")
    simulation = _FakeLayer(bounds=viewport, raise_log=raise_log, name="simulation")
    simulation.gl_widget = _FakeLayer(
        bounds=QRect(0, 0, viewport.width(), viewport.height()),
        raise_log=raise_log,
        name="gl",
    )
    coordinator = HybridViewportCoordinator(
        quick=quick,
        simulation_view=simulation,
        is_viewport_active=lambda: True,
    )
    coordinator._resolve_viewport_rect = lambda: QRect(viewport)
    coordinator._qml_overlay_rects = lambda: [QRect(overlay)]

    coordinator.sync()

    assert simulation.geometry == viewport
    assert simulation.visible
    assert simulation.rendering_enabled
    assert simulation._mask is None
    assert simulation.gl_widget._mask is None
    assert quick._mask.contains(QPoint(15, 15))
    assert not quick._mask.contains(viewport.center())
    assert quick._mask.contains(overlay.center())
    assert quick.update_count == 1
    assert raise_log == ["simulation", "qml"]
