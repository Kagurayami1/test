"""Vision helpers: hand-eye, point-cloud alignment, simulation overlay."""

from welding_app.backend.vision.handeye import load_handeye_matrix
from welding_app.backend.vision.overlay_config import (
    PointCloudOverlayConfig,
    apply_camera_frame_fixes,
    apply_point_cloud_overlay_config,
    load_point_cloud_overlay_config,
)
from welding_app.backend.vision.point_cloud_alignment import (
    camera_points_to_mujoco_sim,
    camera_points_to_robot_base,
    sim_display_matrix_from_overlay_config,
)
from welding_app.backend.vision.point_cloud_overlay import (
    PointCloudOverlayResult,
    format_overlay_log_message,
    transform_capture_to_mujoco_sim,
)

__all__ = [
    "PointCloudOverlayConfig",
    "PointCloudOverlayResult",
    "apply_camera_frame_fixes",
    "apply_point_cloud_overlay_config",
    "camera_points_to_mujoco_sim",
    "camera_points_to_robot_base",
    "format_overlay_log_message",
    "load_handeye_matrix",
    "load_point_cloud_overlay_config",
    "sim_display_matrix_from_overlay_config",
    "transform_capture_to_mujoco_sim",
]
