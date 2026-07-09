from __future__ import annotations

from PySide6.QtCore import QPoint, QRect

from welding_app.hybrid_viewport import (
    HybridViewportCoordinator,
    build_simulation_view_mask,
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


def test_simulation_view_mask_shows_gl_and_exposes_overlay_holes() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)
    overlays = [
        QRect(335, 105, 210, 180),
        QRect(475, 105, 330, 100),
        QRect(885, 105, 60, 60),
        QRect(615, 412, 330, 68),
    ]

    mask = build_simulation_view_mask(viewport, bounds, overlays)

    assert mask.contains(QPoint(320, 240))
    assert not mask.contains(QPoint(15, 15))
    assert not mask.contains(QPoint(320, 15))
    assert not mask.contains(QPoint(610, 30))


def test_simulation_view_mask_exposes_registered_toolbar_dropdown() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)
    dropdown = QRect(505, 88, 120, 185)

    mask = build_simulation_view_mask(viewport, bounds, [dropdown])

    assert not mask.contains(QPoint(200, 20))
    assert mask.contains(QPoint(320, 240))


def test_hybrid_coordinator_reports_all_registered_overlay_rects() -> None:
    root = _FakeRoot(
        [_FakeOverlayItem(active=True, x=505, y=88, width=120, height=185, margin=2)]
    )
    coordinator = object.__new__(HybridViewportCoordinator)
    coordinator._quick = _FakeQuick(root)
    coordinator._quick.rect = lambda: QRect(0, 0, 1280, 720)

    rects = coordinator._qml_overlay_rects()

    assert rects == [QRect(503, 86, 124, 189)]
