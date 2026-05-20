from __future__ import annotations

import os
import sys
import types

os.environ.setdefault("QT_API", "pyside6")

from welding_app.vtk_support import silence_vtk_output_window

silence_vtk_output_window()

sys.modules.setdefault(
    "vtkmodules.vtkRenderingMatplotlib",
    types.ModuleType("vtkmodules.vtkRenderingMatplotlib"),
)

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from welding_app.config import ensure_runtime_dirs
from welding_app.main_window import WeldingMainWindow
from welding_app.styles import APP_STYLE


def main() -> None:
    ensure_runtime_dirs()
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLE)
    window = WeldingMainWindow()
    window.resize(1280, 760)
    window.show()
    QTimer.singleShot(0, window.show_app_maximized)
    sys.exit(app.exec())
