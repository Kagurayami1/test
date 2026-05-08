from __future__ import annotations

import os
import sys
import types
from typing import Type

os.environ.setdefault("QT_API", "pyside6")

sys.modules.setdefault(
    "vtkmodules.vtkRenderingMatplotlib",
    types.ModuleType("vtkmodules.vtkRenderingMatplotlib"),
)

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget


class LauncherWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("09 Robot Planning Sim")
        self.resize(520, 280)
        self._children: list[QMainWindow] = []

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(14)
        self.setCentralWidget(root)

        title = QLabel("09 Robot Planning Sim")
        title.setAlignment(Qt.AlignmentFlag.AlignLeft)
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        layout.addWidget(title)

        intro = QLabel("统一入口：打开原综合仿真平台或原路径规划工作台。")
        intro.setWordWrap(True)
        intro.setStyleSheet("font-size: 13px; color: #555;")
        layout.addWidget(intro)

        sim_btn = QPushButton("打开综合仿真平台（03 功能）")
        sim_btn.setMinimumHeight(42)
        sim_btn.clicked.connect(self.open_sim_platform)
        layout.addWidget(sim_btn)

        planning_btn = QPushButton("打开路径规划工作台（02 功能）")
        planning_btn.setMinimumHeight(42)
        planning_btn.clicked.connect(self.open_planning_workbench)
        layout.addWidget(planning_btn)
        layout.addStretch(1)

    def _show_window(self, cls: Type[QMainWindow], *, width: int, height: int) -> None:
        try:
            window = cls()
        except Exception as exc:
            QMessageBox.critical(self, "启动失败", str(exc))
            return
        window.resize(width, height)
        window.show()
        self._children.append(window)

    def open_sim_platform(self) -> None:
        from welding_app.backend.simulation.robot_demo_pyside6 import MainWindow

        self._show_window(MainWindow, width=1280, height=800)

    def open_planning_workbench(self) -> None:
        from moveit_gui.main_window import MainWindow

        self._show_window(MainWindow, width=1280, height=720)


def main() -> None:
    app = QApplication(sys.argv)
    window = LauncherWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
