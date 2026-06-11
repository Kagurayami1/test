from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class FilletPoseParameters:
    tangent_axis: str = "x"
    travel_angle_deg: float = 0.0
    work_angle_deg: float = 0.0


def classify_weld_seam(
    seam_tangent_m: np.ndarray,
    *,
    horizontal_threshold_deg: float = 30.0,
) -> str:
    tangent = _unit_vector(seam_tangent_m)
    if tangent is None:
        return "unknown"
    xy_norm = float(np.linalg.norm(tangent[:2]))
    angle_deg = abs(math.degrees(math.atan2(float(tangent[2]), xy_norm)))
    return "horizontal" if angle_deg < float(horizontal_threshold_deg) else "vertical"


def build_fillet_frame(
    *,
    seam_tangent_m: np.ndarray,
    approach_axis_m: np.ndarray,
    params: FilletPoseParameters,
) -> np.ndarray | None:
    """Build a fillet weld frame from meaningful seam geometry.

    The frame follows the successful ROS reference project's idea: the seam tangent
    anchors one tool axis, the approach axis points toward/from the weld root, and
    travel/work angles are applied around those physical axes instead of arbitrary
    roll flips.
    """
    reference = compute_reference_welding_pose_frame(
        torch_axis_m=-np.asarray(approach_axis_m, dtype=np.float64).reshape(-1)[:3],
        seam_tangent_m=seam_tangent_m,
        start_point_m=np.zeros(3, dtype=np.float64),
        end_point_m=np.asarray(seam_tangent_m, dtype=np.float64).reshape(-1)[:3],
    )
    if reference is not None:
        tangent_axis = params.tangent_axis.strip().lower()
        if tangent_axis == "y":
            return reference @ _rot_x(-math.radians(float(params.travel_angle_deg))) @ _rot_y(
                math.radians(float(params.work_angle_deg))
            )
        return reference @ _rot_y(math.radians(float(params.travel_angle_deg))) @ _rot_x(
            math.radians(float(params.work_angle_deg))
        )

    z_axis = _unit_vector(approach_axis_m)
    tangent = _unit_vector(seam_tangent_m)
    if z_axis is None or tangent is None:
        return None

    tangent = tangent - np.dot(tangent, z_axis) * z_axis
    tangent = _unit_vector(tangent, fallback=_orthogonal_to(z_axis))
    if tangent is None:
        return None

    tangent_axis = params.tangent_axis.strip().lower()
    if tangent_axis == "y":
        y_axis = tangent
        x_axis = _unit_vector(np.cross(y_axis, z_axis), fallback=_orthogonal_to(z_axis))
        if x_axis is None:
            return None
        y_axis = _unit_vector(np.cross(z_axis, x_axis), fallback=y_axis)
        base = np.column_stack([x_axis, y_axis, z_axis])
        return base @ _rot_x(-math.radians(float(params.travel_angle_deg))) @ _rot_y(
            math.radians(float(params.work_angle_deg))
        )

    x_axis = tangent
    y_axis = _unit_vector(np.cross(z_axis, x_axis), fallback=_orthogonal_to(z_axis))
    if y_axis is None:
        return None
    x_axis = _unit_vector(np.cross(y_axis, z_axis), fallback=x_axis)
    base = np.column_stack([x_axis, y_axis, z_axis])
    return base @ _rot_y(math.radians(float(params.travel_angle_deg))) @ _rot_x(
        math.radians(float(params.work_angle_deg))
    )


def compute_reference_welding_pose_frame(
    *,
    torch_axis_m: np.ndarray,
    seam_tangent_m: np.ndarray,
    start_point_m: np.ndarray,
    end_point_m: np.ndarray,
) -> np.ndarray | None:
    """Port the core pose construction from the reference motion_planning project.

    In that project, ``fangxiang`` is the desired welding gun negative-Z axis and
    ``hanfeng`` is the seam direction. The resulting matrix keeps the tool -Z
    axis on ``fangxiang`` and resolves the remaining yaw using horizontal/vertical
    seam discrimination.
    """
    direction = _unit_vector(torch_axis_m)
    tangent = _unit_vector(seam_tangent_m)
    if direction is None or tangent is None:
        return None
    x, y, z = direction
    rotx = -math.atan2(float(y), float(z))
    roty = math.atan2(float(x), math.sqrt(float(y * y + z * z)))

    a = _rot_x(rotx)
    b = _rot_y(roty)
    bb = tangent @ (a @ b)
    seam_type = classify_weld_seam(
        np.asarray(end_point_m, dtype=np.float64).reshape(-1)[:3]
        - np.asarray(start_point_m, dtype=np.float64).reshape(-1)[:3]
    )
    if seam_type == "horizontal":
        rotz = math.atan2(float(bb[0]), float(-bb[1]))
    else:
        rotz = math.atan2(float(bb[1]), float(bb[0]))

    c = _rot_z(rotz)
    d = _rot_x(math.pi)
    rot = a @ b @ c @ d
    return _project_to_rotation(rot)


def _unit_vector(
    vector: np.ndarray,
    *,
    fallback: np.ndarray | None = None,
) -> np.ndarray | None:
    arr = np.asarray(vector, dtype=np.float64).reshape(-1)[:3]
    norm = float(np.linalg.norm(arr))
    if np.isfinite(norm) and norm > 1e-12:
        return arr / norm
    if fallback is None:
        return None
    fb = np.asarray(fallback, dtype=np.float64).reshape(3)
    fb_norm = float(np.linalg.norm(fb))
    if np.isfinite(fb_norm) and fb_norm > 1e-12:
        return fb / fb_norm
    return None


def _orthogonal_to(vector: np.ndarray) -> np.ndarray:
    v = _unit_vector(vector)
    if v is None:
        return np.array([1.0, 0.0, 0.0], dtype=np.float64)
    candidate = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    if abs(float(np.dot(candidate, v))) > 0.85:
        candidate = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    out = candidate - np.dot(candidate, v) * v
    unit = _unit_vector(out)
    return unit if unit is not None else np.array([1.0, 0.0, 0.0], dtype=np.float64)


def _rot_x(angle_rad: float) -> np.ndarray:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def _rot_y(angle_rad: float) -> np.ndarray:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def _rot_z(angle_rad: float) -> np.ndarray:
    c, s = math.cos(angle_rad), math.sin(angle_rad)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


def _project_to_rotation(matrix: np.ndarray) -> np.ndarray:
    u, _, vh = np.linalg.svd(np.asarray(matrix, dtype=np.float64).reshape(3, 3))
    rot = u @ vh
    if float(np.linalg.det(rot)) < 0.0:
        u[:, -1] *= -1.0
        rot = u @ vh
    return rot
