"""Simulation overlay tuning (``assets/calibration/point_cloud_overlay.json``)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class PointCloudOverlayConfig:
    """Per-field semantics — see ``docs/点云仿真叠加说明.md``."""

    camera_flip_x: bool = False
    camera_flip_y: bool = False
    camera_flip_z: bool = False
    flip_x: bool = False
    flip_y: bool = False
    flip_z: bool = False
    offset_m: tuple[float, float, float] = (0.0, 0.0, 0.0)
    sim_from_base: tuple[tuple[float, float, float, float], ...] | None = None

    @property
    def camera_signs(self) -> np.ndarray:
        return np.array(
            [
                -1.0 if self.camera_flip_x else 1.0,
                -1.0 if self.camera_flip_y else 1.0,
                -1.0 if self.camera_flip_z else 1.0,
            ],
            dtype=float,
        )

    @property
    def signs(self) -> np.ndarray:
        return np.array(
            [
                -1.0 if self.flip_x else 1.0,
                -1.0 if self.flip_y else 1.0,
                -1.0 if self.flip_z else 1.0,
            ],
            dtype=float,
        )


def load_point_cloud_overlay_config(path: str | Path) -> PointCloudOverlayConfig:
    config_path = Path(path)
    if not config_path.exists():
        return PointCloudOverlayConfig()
    data = json.loads(config_path.read_text(encoding="utf-8"))
    offset = data.get("offset_m", (0.0, 0.0, 0.0))
    if not isinstance(offset, (list, tuple)) or len(offset) != 3:
        raise ValueError("point_cloud_overlay.json: offset_m must be 3 numbers.")
    sim_raw = data.get("sim_from_base")
    sim_from_base = None
    if sim_raw is not None:
        rows = [tuple(float(x) for x in row) for row in sim_raw]
        if len(rows) != 4 or any(len(row) != 4 for row in rows):
            raise ValueError("point_cloud_overlay.json: sim_from_base must be 4x4.")
        sim_from_base = tuple(rows)

    return PointCloudOverlayConfig(
        camera_flip_x=bool(data.get("camera_flip_x", False)),
        camera_flip_y=bool(data.get("camera_flip_y", False)),
        camera_flip_z=bool(data.get("camera_flip_z", False)),
        flip_x=bool(data.get("flip_x", False)),
        flip_y=bool(data.get("flip_y", False)),
        flip_z=bool(data.get("flip_z", False)),
        offset_m=tuple(float(v) for v in offset),
        sim_from_base=sim_from_base,
    )


def apply_camera_frame_fixes(
    camera_points: np.ndarray,
    config: PointCloudOverlayConfig,
) -> np.ndarray:
    """Axis flips in camera frame, applied before hand-eye."""
    points = np.asarray(camera_points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3:
        raise ValueError("Camera points must be Nx3.")
    return points * config.camera_signs


def apply_point_cloud_overlay_config(
    points_m: np.ndarray,
    config: PointCloudOverlayConfig,
) -> np.ndarray:
    """Axis flips and translation in MuJoCo base frame (meters), after hand-eye."""
    points = np.asarray(points_m, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3:
        raise ValueError("Point cloud overlay points must be Nx3.")
    return points * config.signs + np.asarray(config.offset_m, dtype=float)
