from __future__ import annotations

from pathlib import Path

import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor
from PySide6.QtWidgets import QVBoxLayout, QWidget


class PointCloudView(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.plotter = QtInteractor(self)
        self.plotter.set_background("#101820")
        layout.addWidget(self.plotter)
        self._cloud_actor = None
        self._sample_actor = None
        self._mesh_actor = None
        self.plotter.add_axes()

    def show_scene(
        self,
        target_points: np.ndarray | None,
        sampled_stl_points: np.ndarray | None,
        stl_path: Path | None,
        stl_transform: np.ndarray,
    ) -> None:
        self.plotter.clear()
        self.plotter.add_axes()
        if target_points is not None and target_points.size:
            self._add_points(target_points, color="#00d5ff", point_size=3.0)
        if sampled_stl_points is not None and sampled_stl_points.size:
            transformed = _apply_transform(sampled_stl_points, stl_transform)
            self._add_points(transformed, color="#ffb000", point_size=4.0)
        if stl_path is not None and Path(stl_path).is_file():
            mesh = pv.read(str(stl_path))
            mesh.transform(stl_transform, inplace=True)
            self.plotter.add_mesh(mesh, color="#c8ccd0", opacity=0.45, smooth_shading=True)
        self.plotter.reset_camera()

    def _add_points(self, points: np.ndarray, *, color: str, point_size: float) -> None:
        cloud = pv.PolyData(np.asarray(points, dtype=float))
        self.plotter.add_points(cloud, color=color, point_size=point_size, render_points_as_spheres=True)


def _apply_transform(points: np.ndarray, transform: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    homogeneous = np.column_stack((pts, np.ones(pts.shape[0], dtype=float)))
    return (np.asarray(transform, dtype=float) @ homogeneous.T).T[:, :3]
