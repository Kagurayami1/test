from __future__ import annotations

from PySide6.QtCore import QPoint, QRect

from welding_app.qml_app import (
    HybridViewportCoordinator,
    build_simulation_view_mask,
    viewport_overlay_rects,
)


class _FakeQuick:
    def __init__(self, root) -> None:
        self._root = root

    def rootObject(self):
        return self._root


class _FakeRoot:
    def __init__(self, toolbar) -> None:
        self._toolbar = toolbar

    def findChild(self, _type, name: str):
        return self._toolbar if name == "mainToolbar" else None


class _FakeToolbar:
    def __init__(self) -> None:
        self._properties = {
            "globalParamsMenuOpen": True,
            "globalParamsMenuX": 505,
            "globalParamsMenuY": 58,
            "globalParamsMenuWidth": 120,
            "globalParamsMenuHeight": 185,
        }

    def property(self, name: str):
        return self._properties.get(name)

    def mapToItem(self, _root, point):
        return QPoint(int(point.x()), int(point.y()) + 30)


def test_viewport_overlay_rects_match_qml_panels() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)

    overlays = viewport_overlay_rects(viewport, bounds)

    assert len(overlays) == 4
    assert overlays[0].contains(QPoint(335, 105))
    assert overlays[1].contains(QPoint(640, 105))
    assert overlays[2].contains(QPoint(930, 120))
    assert overlays[3].contains(QPoint(620, 460))


def test_viewport_overlay_rects_include_toolbar_dropdowns() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)
    dropdown = QRect(505, 88, 120, 185)

    overlays = viewport_overlay_rects(viewport, bounds, [dropdown])

    assert len(overlays) == 5
    assert overlays[-1].contains(QPoint(520, 100))


def test_simulation_view_mask_shows_gl_and_exposes_overlay_holes() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)

    mask = build_simulation_view_mask(viewport, bounds)

    assert mask.contains(QPoint(320, 240))
    assert not mask.contains(QPoint(15, 15))
    assert not mask.contains(QPoint(320, 15))
    assert not mask.contains(QPoint(610, 30))


def test_simulation_view_mask_exposes_toolbar_dropdown() -> None:
    bounds = QRect(0, 0, 1280, 720)
    viewport = QRect(320, 90, 640, 405)
    dropdown = QRect(505, 88, 120, 185)

    mask = build_simulation_view_mask(viewport, bounds, [dropdown])

    assert not mask.contains(QPoint(200, 20))
    assert mask.contains(QPoint(320, 240))


def test_hybrid_coordinator_reports_open_toolbar_dropdown_rect() -> None:
    toolbar = _FakeToolbar()
    root = _FakeRoot(toolbar)
    coordinator = object.__new__(HybridViewportCoordinator)
    coordinator._quick = _FakeQuick(root)

    rects = coordinator._qml_overlay_rects()

    assert rects == [QRect(503, 86, 124, 189)]
