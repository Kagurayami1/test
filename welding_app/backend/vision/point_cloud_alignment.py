from __future__ import annotations

import numpy as np

from welding_app.backend.vision.math_utils import homogeneous_from_xyzrpy, transform_points

_UNIT_TO_MM = {
    "mm": 1.0,
    "millimeter": 1.0,
    "millimeters": 1.0,
    "m": 1000.0,
    "meter": 1000.0,
    "meters": 1000.0,
}
_MM_TO_UNIT = {
    "mm": 1.0,
    "millimeter": 1.0,
    "millimeters": 1.0,
    "m": 0.001,
    "meter": 0.001,
    "meters": 0.001,
}


def camera_points_to_robot_base(
    camera_points: np.ndarray,
    *,
    robot_tcp_xyzrpy: tuple[float, float, float, float, float, float],
    handeye_t_e_c: np.ndarray,
    point_unit: str = "mm",
    output_unit: str = "mm",
    angle_unit: str = "deg",
) -> np.ndarray:
    """Transform camera-frame points to robot base (``3d_reconstruction`` convention).

    ``P_B = T_B_E @ T_E_C @ P_C``

    - ``robot_tcp_xyzrpy``: SDK-reported TCP, position mm, RPY deg (same as rceshi).
    - ``handeye_t_e_c``: 4×4 ``T_E_C`` from ``EHMatrix.txt`` or ``HANDEYE`` block.
    """
    point_scale = _UNIT_TO_MM.get(point_unit.lower())
    output_scale = _MM_TO_UNIT.get(output_unit.lower())
    if point_scale is None:
        raise ValueError(f"Unsupported input point unit: {point_unit}")
    if output_scale is None:
        raise ValueError(f"Unsupported output point unit: {output_unit}")

    points_mm = np.asarray(camera_points, dtype=float) * point_scale
    t_b_e = homogeneous_from_xyzrpy(robot_tcp_xyzrpy, angle_unit=angle_unit)
    base_points_mm = transform_points(points_mm, t_b_e @ handeye_t_e_c)
    return base_points_mm * output_scale


def camera_points_to_mujoco_sim(
    camera_points: np.ndarray,
    *,
    robot_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float],
    handeye_t_e_c: np.ndarray,
    point_unit: str = "mm",
    sim_from_robot_base: np.ndarray | None = None,
) -> np.ndarray:
    """Robot-base points in meters for MuJoCo (``base_link`` at world origin).

    Applies hand-eye + mm→m only. Optional ``sim_from_robot_base`` comes from
    ``point_cloud_overlay.json`` (``sim_from_base``) for fine tuning.
    """
    points_m = camera_points_to_robot_base(
        camera_points,
        robot_tcp_xyzrpy=robot_tcp_xyzrpy_mm_deg,
        handeye_t_e_c=handeye_t_e_c,
        point_unit=point_unit,
        output_unit="m",
        angle_unit="deg",
    )
    if sim_from_robot_base is None:
        return points_m
    return transform_points(points_m, sim_from_robot_base)


def sim_display_matrix_from_overlay_config(
    sim_from_base: list[list[float]] | None,
) -> np.ndarray | None:
    """Parse optional 4×4 ``sim_from_base`` from overlay JSON."""
    if sim_from_base is None:
        return None
    matrix = np.asarray(sim_from_base, dtype=float).reshape(4, 4)
    if not np.isfinite(matrix).all():
        raise ValueError("sim_from_base must be a finite 4x4 matrix.")
    return matrix
