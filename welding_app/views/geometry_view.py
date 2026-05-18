from __future__ import annotations

import sys
import types
from pathlib import Path

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

sys.modules.setdefault(
    "vtkmodules.vtkRenderingMatplotlib",
    types.ModuleType("vtkmodules.vtkRenderingMatplotlib"),
)

import pyvista as pv
from pyvistaqt import QtInteractor

from welding_app.io.pcd import read_pcd


class GeometryView(QWidget):
    logMessage = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.plotter = QtInteractor(self)
        self.plotter.set_background("#0b0f14", top="#151b22")
        self.plotter.enable_trackball_style()
        # 仅保留左下角朝向轴；不用 show_grid(location="outer")，避免点云外包一层刻度坐标框。
        self.plotter.add_axes(line_width=2, labels_off=True)
        self._add_reference_floor()
        layout.addWidget(self.plotter)

        self.hint = QLabel("鼠标左键旋转 / 右键或滚轮缩放 / 中键平移")
        self.hint.setStyleSheet(
            "background:#0d141b; color:#8fa4b7; padding:7px 10px;"
            "border-top:1px solid #24313d;"
        )
        layout.addWidget(self.hint)

        self._point_cloud_actor = None
        self._stl_actor = None
        self._trajectory_actor = None
        self._tcp_marker_actor = None

    def _add_reference_floor(self) -> None:
        """Optional ground hint only; no outer bounding-box grid."""
        try:
            self.plotter.add_mesh(
                pv.Plane(center=(0, 0, 0), direction=(0, 0, 1), i_size=2.0, j_size=2.0),
                color="#18202a",
                opacity=0.35,
                pickable=False,
                name="work_floor",
            )
        except Exception:
            pass

    def load_point_cloud(self, path: str | Path) -> None:
        cloud = read_pcd(path)
        poly = pv.PolyData(cloud.points)
        if cloud.colors is not None:
            poly["rgb"] = cloud.colors
            kwargs = {"rgb": True}
        else:
            kwargs = {"color": "#49b6ff"}

        if self._point_cloud_actor is not None:
            self.plotter.remove_actor(self._point_cloud_actor)
        self._point_cloud_actor = self.plotter.add_points(
            poly,
            point_size=2,
            render_points_as_spheres=False,
            name="point_cloud",
            **kwargs,
        )
        self.plotter.reset_camera()
        self.logMessage.emit(f"已加载点云：{Path(path).name}，点数 {len(cloud.points)}", "INFO")

    def load_stl(self, path: str | Path) -> None:
        mesh = pv.read(str(path))
        if self._stl_actor is not None:
            self.plotter.remove_actor(self._stl_actor)
        self._stl_actor = self.plotter.add_mesh(
            mesh,
            color="#9ca3af",
            opacity=0.72,
            smooth_shading=True,
            show_edges=True,
            edge_color="#2f3b46",
            name="stl_model",
        )
        self.plotter.reset_camera()
        self.logMessage.emit(f"已加载 STL：{Path(path).name}", "INFO")

    def show_tcp_trajectory(self, points: np.ndarray) -> None:
        if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2:
            self.logMessage.emit("TCP 轨迹点不足，无法显示", "WARN")
            return

        poly = pv.PolyData(points)
        lines = np.hstack([[len(points)], np.arange(len(points), dtype=np.int64)])
        poly.lines = lines

        if self._trajectory_actor is not None:
            self.plotter.remove_actor(self._trajectory_actor)
        if self._tcp_marker_actor is not None:
            self.plotter.remove_actor(self._tcp_marker_actor)

        self._trajectory_actor = self.plotter.add_mesh(
            poly,
            color="#ffb020",
            line_width=5,
            render_lines_as_tubes=True,
            name="tcp_trajectory",
        )
        self._tcp_marker_actor = self.plotter.add_mesh(
            pv.Sphere(radius=0.015, center=points[-1]),
            color="#22d3ee",
            name="tcp_marker",
        )
        self.plotter.reset_camera()
        self.logMessage.emit(f"已显示 TCP 轨迹：{len(points)} 个点", "INFO")

    def clear_scene(self) -> None:
        for actor in [self._point_cloud_actor, self._stl_actor, self._trajectory_actor, self._tcp_marker_actor]:
            if actor is not None:
                try:
                    self.plotter.remove_actor(actor)
                except Exception:
                    pass
        self._point_cloud_actor = None
        self._stl_actor = None
        self._trajectory_actor = None
        self._tcp_marker_actor = None
        self.logMessage.emit("工程几何视图已清空", "INFO")
