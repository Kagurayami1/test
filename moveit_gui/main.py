from __future__ import annotations

import os
import sys
import types

# 须在导入 QtPy / PyVistaQt 之前指定，与 PySide6 一致
os.environ.setdefault("QT_API", "pyside6")

from PySide6.QtWidgets import QApplication


def _patch_missing_vtk_optional_modules() -> None:
    # Some conda-forge VTK builds do not ship this optional module, while
    # PyVista imports it for side effects. This viewer does not use that backend.
    sys.modules.setdefault(
        "vtkmodules.vtkRenderingMatplotlib",
        types.ModuleType("vtkmodules.vtkRenderingMatplotlib"),
    )


def _require_vtk_view_deps() -> None:
    _patch_missing_vtk_optional_modules()
    try:
        import pyvista  # noqa: F401
        import vtk  # noqa: F401
        from pyvistaqt import QtInteractor  # noqa: F401
    except ImportError as e:
        print(
            "缺少 VTK 界面依赖。请运行: py -3 -m pip install pyvista pyvistaqt",
            file=sys.stderr,
        )
        print(e, file=sys.stderr)
        sys.exit(1)


def main() -> None:
    _require_vtk_view_deps()
    from moveit_gui.main_window import MainWindow

    app = QApplication(sys.argv)
    w = MainWindow()
    w.resize(1280, 720)
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
