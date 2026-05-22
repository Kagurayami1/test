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

from PySide6.QtCore import Qt
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication

from welding_app.config import ensure_runtime_dirs
from welding_app.main_window import WeldingMainWindow
from welding_app.styles import apply_app_style


def main() -> None:
    ensure_runtime_dirs()
    # 与仿真 GL 一致，减少 Windows 上 OpenGL 表面重建导致的闪窗
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseDesktopOpenGL, True)
    fmt = QSurfaceFormat()
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)
    apply_app_style(app)

    window = WeldingMainWindow()
    window.prepare_first_show()
    window.show()
    sys.exit(app.exec())
