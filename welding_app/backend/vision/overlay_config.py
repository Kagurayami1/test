"""Simulation overlay tuning (``assets/calibration/point_cloud_overlay.json``)."""

from __future__ import annotations

import json
import math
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
    local_yaw_deg: float = 0.0
    use_pcd_color: bool = True
    point_color_rgb: tuple[float, float, float] | None = None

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


def camera_flip_homogeneous_matrix(config: PointCloudOverlayConfig) -> np.ndarray:
    """4×4 axis flip in camera frame (same as ``apply_camera_frame_fixes``)."""
    matrix = np.eye(4, dtype=float)
    matrix[0, 0] = config.camera_signs[0]
    matrix[1, 1] = config.camera_signs[1]
    matrix[2, 2] = config.camera_signs[2]
    return matrix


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

    color_raw = data.get("point_color_rgb")
    point_color_rgb = None
    if color_raw is not None:
        if not isinstance(color_raw, (list, tuple)) or len(color_raw) != 3:
            raise ValueError("point_cloud_overlay.json: point_color_rgb must be [R,G,B] 0-255.")
        point_color_rgb = tuple(float(np.clip(v, 0.0, 255.0)) for v in color_raw)

    return PointCloudOverlayConfig(
        camera_flip_x=bool(data.get("camera_flip_x", False)),
        camera_flip_y=bool(data.get("camera_flip_y", False)),
        camera_flip_z=bool(data.get("camera_flip_z", False)),
        flip_x=bool(data.get("flip_x", False)),
        flip_y=bool(data.get("flip_y", False)),
        flip_z=bool(data.get("flip_z", False)),
        offset_m=tuple(float(v) for v in offset),
        sim_from_base=sim_from_base,
        local_yaw_deg=float(data.get("local_yaw_deg", 0.0)),
        use_pcd_color=bool(data.get("use_pcd_color", True)),
        point_color_rgb=point_color_rgb,
    )


def sim_display_homogeneous_matrix(config: PointCloudOverlayConfig) -> np.ndarray | None:
    """Robot-base to simulation display correction, shared by point cloud and STL."""
    if config.sim_from_base is None:
        return None
    return np.asarray(config.sim_from_base, dtype=float).reshape(4, 4)


def local_yaw_rotation_matrix(config: PointCloudOverlayConfig) -> np.ndarray | None:
    """Local Z-axis rotation used when the object center is correct but heading is not."""
    if math.isclose(config.local_yaw_deg, 0.0, abs_tol=1e-12):
        return None
    yaw = math.radians(config.local_yaw_deg)
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array(
        [
            [c, -s, 0.0],
            [s, c, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=float,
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


def resolve_overlay_display_colors(
    cloud_colors: np.ndarray | None,
    *,
    config: PointCloudOverlayConfig,
    n_points: int,
) -> np.ndarray:
    """Return Nx3 float RGB in 0..1 for simulation overlay drawing."""
    from welding_app.config import SIMULATION_POINT_CLOUD_DEFAULT_RGB_01

    if (
        config.use_pcd_color
        and cloud_colors is not None
        and len(cloud_colors) == n_points
    ):
        colors = np.asarray(cloud_colors)
        if colors.dtype.kind in {"u", "i"}:
            return np.clip(colors[:, :3].astype(np.float32) / 255.0, 0.0, 1.0)
        return np.clip(colors[:, :3].astype(np.float32), 0.0, 1.0)

    if config.point_color_rgb is not None:
        rgb01 = np.array(config.point_color_rgb, dtype=np.float32) / 255.0
    else:
        rgb01 = np.array(SIMULATION_POINT_CLOUD_DEFAULT_RGB_01, dtype=np.float32)
    return np.tile(rgb01, (n_points, 1))
