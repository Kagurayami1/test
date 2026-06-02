"""Camera point cloud → MuJoCo simulation overlay (single entry for UI)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from welding_app.backend.vision.handeye import load_handeye_matrix
from welding_app.backend.vision.overlay_config import (
    PointCloudOverlayConfig,
    apply_camera_frame_fixes,
    apply_point_cloud_overlay_config,
    load_point_cloud_overlay_config,
    local_yaw_rotation_matrix,
    resolve_overlay_display_colors,
    sim_display_homogeneous_matrix,
)
from welding_app.backend.vision.point_cloud_alignment import camera_points_to_mujoco_sim
from welding_app.io.pcd import PcdCloud, read_pcd, subsample_pcd_cloud


@dataclass(frozen=True)
class PointCloudOverlayResult:
    """Transformed cloud ready for MuJoCo GL overlay."""

    points_m: np.ndarray
    colors: np.ndarray | None
    tcp_pose_mm_deg: tuple[float, float, float, float, float, float]
    point_count: int
    bounds_min_m: tuple[float, float, float]
    bounds_max_m: tuple[float, float, float]


def transform_capture_to_mujoco_sim(
    pcd_path: str | Path,
    *,
    robot_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float],
    handeye_path: str | Path,
    overlay_config_path: str | Path,
    max_points: int = 12000,
    read_max_points: int | None = None,
) -> PointCloudOverlayResult:
    """Run the full overlay transform chain used by the execution UI.

    Chain (aligned with ``3d_reconstruction``)::

        P_C  --[optional camera_flip]-->  P_C'
        P_B  = T_B_E(raw TCP, deg) @ T_E_C @ P_C'     (robot base, mm)
        P_sim = mm_to_m(P_B)  @ optional sim_from_base @ flip/offset

    Do **not** apply ``tcp_calib`` or JAKA vendor TCP axis fix here; those map
    reported TCP to ``attachment_site`` for IK only.
    """
    handeye = load_handeye_matrix(handeye_path)
    overlay_config = load_point_cloud_overlay_config(overlay_config_path)
    sim_from_base = sim_display_homogeneous_matrix(overlay_config)

    read_cap = int(read_max_points) if read_max_points is not None else int(max_points)
    cloud = read_pcd(pcd_path, max_points=read_cap)
    cloud = subsample_pcd_cloud(cloud, max_points)
    camera_points = apply_camera_frame_fixes(cloud.points, overlay_config)
    points_m = camera_points_to_mujoco_sim(
        camera_points,
        robot_tcp_xyzrpy_mm_deg=robot_tcp_xyzrpy_mm_deg,
        handeye_t_e_c=handeye,
        point_unit="mm",
        sim_from_robot_base=sim_from_base,
    )
    points_m = apply_point_cloud_overlay_config(points_m, overlay_config)
    points_m = _apply_local_yaw_about_centroid(points_m, overlay_config)

    color_source = cloud.colors
    finite = np.isfinite(points_m).all(axis=1)
    if not finite.all():
        points_m = points_m[finite]
        if color_source is not None and len(color_source) == len(finite):
            color_source = color_source[finite]

    if len(points_m) == 0:
        raise ValueError("Point cloud has no finite points after transform.")

    mins = points_m.min(axis=0)
    maxs = points_m.max(axis=0)
    display_colors = resolve_overlay_display_colors(
        color_source,
        config=overlay_config,
        n_points=len(points_m),
    )
    return PointCloudOverlayResult(
        points_m=points_m,
        colors=display_colors,
        tcp_pose_mm_deg=robot_tcp_xyzrpy_mm_deg,
        point_count=len(points_m),
        bounds_min_m=(float(mins[0]), float(mins[1]), float(mins[2])),
        bounds_max_m=(float(maxs[0]), float(maxs[1]), float(maxs[2])),
    )


def _apply_local_yaw_about_centroid(
    points_m: np.ndarray,
    config: PointCloudOverlayConfig,
) -> np.ndarray:
    rotation = local_yaw_rotation_matrix(config)
    if rotation is None or len(points_m) == 0:
        return points_m
    center = np.nanmean(points_m, axis=0)
    return (np.asarray(points_m, dtype=float) - center) @ rotation.T + center


def format_overlay_log_message(result: PointCloudOverlayResult, *, drawn: int) -> tuple[str, str]:
    """Return ``(message, level)`` for the run log panel."""
    if drawn == 0:
        return "采集结果叠加失败：没有可显示的数据。", "WARN"
    if drawn < result.point_count:
        return "采集结果已叠加到仿真画面，部分数据已自动简化以保证流畅显示。", "INFO"
    return "采集结果已叠加到仿真画面。", "INFO"
