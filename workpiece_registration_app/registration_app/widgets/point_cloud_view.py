from __future__ import annotations

from pathlib import Path

import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor
from PySide6.QtWidgets import QVBoxLayout, QWidget

from registration_app.config import DEFAULT_DISPLAY_POINTS


class PointCloudView(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("pointCloudView")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 14, 10, 14)
        self.plotter = QtInteractor(self)
        self.plotter.set_background("#0e1a23")
        layout.addWidget(self.plotter)
        self._cached_mesh_path: Path | None = None
        self._cached_mesh: pv.PolyData | None = None
        self.plotter.add_axes()
        self.setStyleSheet(
            """
            QWidget#pointCloudView {
                background: #07131b;
            }
            """
        )

    def show_scene(
        self,
        target_points: np.ndarray | None,
        sampled_stl_points: np.ndarray | None,
        stl_path: Path | None,
        stl_transform: np.ndarray,
        *,
        reset_camera: bool = True,
        max_display_points: int = DEFAULT_DISPLAY_POINTS,
        target_point_size: float = 3.0,
        stl_point_size: float = 4.0,
        mesh_opacity: float = 0.45,
    ) -> None:
        self.plotter.clear()
        self.plotter.add_axes()
        if target_points is not None and target_points.size:
            display_target = _subsample_for_display(target_points, max_display_points)
            self._add_points(display_target, color="#00d5ff", point_size=target_point_size)
        if sampled_stl_points is not None and sampled_stl_points.size:
            display_source = _subsample_for_display(sampled_stl_points, max_display_points)
            transformed = _apply_transform(display_source, stl_transform)
            self._add_points(transformed, color="#ffb000", point_size=stl_point_size)
        if stl_path is not None and Path(stl_path).is_file():
            mesh = self._load_mesh(stl_path)
            mesh = mesh.copy(deep=True)
            mesh.transform(stl_transform, inplace=True)
            self.plotter.add_mesh(mesh, color="#c8ccd0", opacity=mesh_opacity, smooth_shading=True)
        if reset_camera:
            self.plotter.reset_camera()

    def _load_mesh(self, stl_path: Path) -> pv.PolyData:
        path = Path(stl_path)
        if self._cached_mesh_path == path and self._cached_mesh is not None:
            return self._cached_mesh
        mesh = pv.read(str(path))
        self._cached_mesh_path = path
        self._cached_mesh = mesh
        return mesh

    def _add_points(self, points: np.ndarray, *, color: str, point_size: float) -> None:
        cloud = pv.PolyData(np.asarray(points, dtype=float))
        self.plotter.add_points(cloud, color=color, point_size=point_size, render_points_as_spheres=True)


def _subsample_for_display(points: np.ndarray, max_points: int) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    if max_points <= 0 or pts.shape[0] <= max_points:
        return pts
    step = int(np.ceil(pts.shape[0] / max_points))
    return pts[::step]


def _apply_transform(points: np.ndarray, transform: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    homogeneous = np.column_stack((pts, np.ones(pts.shape[0], dtype=float)))
    return (np.asarray(transform, dtype=float) @ homogeneous.T).T[:, :3]
