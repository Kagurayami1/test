from __future__ import annotations

import os
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWidget

from welding_app.views import geometry_view
from welding_app.views.geometry_view import GeometryView


class _FakePv:
    @staticmethod
    def Plane(**_: Any) -> object:  # noqa: N802
        return object()


class _FakeInteractor(QWidget):
    def set_background(self, *_: Any, **__: Any) -> None:
        pass

    def enable_trackball_style(self) -> None:
        pass

    def add_axes(self, *_: Any, **__: Any) -> None:
        pass

    def add_mesh(self, *_: Any, **__: Any) -> object:
        return object()


def test_plotter_initialization_is_reentrant_safe(monkeypatch) -> None:
    QApplication.instance() or QApplication([])
    view = GeometryView(context_menu_enabled=False)

    reentered = False

    class ReentrantInteractor(_FakeInteractor):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            nonlocal reentered
            super().__init__(*args, **kwargs)
            if not reentered:
                reentered = True
                view.ensure_plotter_ready()

    monkeypatch.setattr(
        geometry_view,
        "_import_pyvista",
        lambda: (_FakePv, ReentrantInteractor),
    )

    view.ensure_plotter_ready()
    view.ensure_plotter_ready()

    assert view._plotter_ready is True
    assert view._plotter_widget is not None
    assert view._plotter_placeholder is None
