from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from welding_app.backend.vision.handeye import load_handeye_matrix
from welding_app.backend.vision.math_utils import homogeneous_from_xyzrpy
from welding_app.backend.vision.overlay_config import (
    camera_flip_homogeneous_matrix,
    load_point_cloud_overlay_config,
)
from welding_app.config import DEFAULT_HANDEYE_MATRIX_PATH, POINT_CLOUD_OVERLAY_CONFIG_PATH


SUPPORTED_SCHEMA_VERSION = 1
SUPPORTED_FRAMES = frozenset({"camera", "robot_base"})


@dataclass(frozen=True)
class WorkpieceRegistrationMetrics:
    coarse_method: str
    fine_method: str
    fitness: float
    rmse_mm: float
    source_point_count: int
    sampled_stl_point_count: int
    duration_ms: int


@dataclass(frozen=True)
class LoadedWorkpiecePoseResult:
    workpiece_id: str
    workpiece_name: str
    stl_path: Path
    frame: str
    transform_4x4: np.ndarray
    pos_mm: list[float]
    quat_wxyz: list[float]
    registration: WorkpieceRegistrationMetrics
    capture_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float] | None = None
    mesh_scale_signs: tuple[float, float, float] = (1.0, 1.0, 1.0)
    collision_enabled: bool = True


def load_workpiece_pose_result(path: Path) -> LoadedWorkpiecePoseResult:
    json_path = Path(path)
    if not json_path.is_file():
        raise FileNotFoundError(f"Pose result JSON does not exist: {json_path}")

    data = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Pose result JSON must contain an object.")

    schema_version = int(_required(data, "schema_version"))
    if schema_version != SUPPORTED_SCHEMA_VERSION:
        raise ValueError(f"Unsupported pose result schema_version: {schema_version}")

    frame = str(_required(data, "frame"))
    if frame not in SUPPORTED_FRAMES:
        raise ValueError(f"Pose result frame must be one of: {sorted(SUPPORTED_FRAMES)}.")

    capture_tcp = _optional_tcp_pose(data.get("capture_tcp_xyzrpy_mm_deg"))

    stl_path = Path(str(_required(data, "stl_path")))
    if not stl_path.is_file():
        raise FileNotFoundError(f"STL file does not exist: {stl_path}")

    transform = np.asarray(_required(data, "transform_4x4"), dtype=float)
    if not _is_valid_rigid_transform(transform):
        raise ValueError("Pose result transform_4x4 is not a valid rigid transform.")

    pos_mm = _float_list(_required(data, "pos_mm"), "pos_mm", 3)
    quat_wxyz = _float_list(_required(data, "quat_wxyz"), "quat_wxyz", 4)
    registration = _registration_metrics(_required(data, "registration"))
    collision_enabled = _collision_enabled(data.get("simulation"))

    return LoadedWorkpiecePoseResult(
        workpiece_id=str(_required(data, "workpiece_id")),
        workpiece_name=str(_required(data, "workpiece_name")),
        stl_path=stl_path,
        frame=frame,
        transform_4x4=transform,
        pos_mm=pos_mm,
        quat_wxyz=quat_wxyz,
        registration=registration,
        capture_tcp_xyzrpy_mm_deg=capture_tcp,
        collision_enabled=collision_enabled,
    )


def resolve_pose_result_to_robot_base(
    pose_result: LoadedWorkpiecePoseResult,
    *,
    handeye_path: Path | str | None = None,
    capture_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float] | None = None,
    overlay_config_path: Path | str | None = None,
) -> LoadedWorkpiecePoseResult:
    """Map STL pose into robot base frame, applying hand-eye when source is camera.

    When ``frame`` is ``camera``, applies the same ``camera_flip_*`` as point cloud
    overlay (from ``point_cloud_overlay.json``) before hand-eye::

        P_B = T_B_E @ T_E_C @ T_cam_flip @ T_stl_cam @ P_stl
    """
    if pose_result.frame == "robot_base":
        return pose_result

    tcp = capture_tcp_xyzrpy_mm_deg or pose_result.capture_tcp_xyzrpy_mm_deg
    if tcp is None:
        raise ValueError(
            "Camera-frame pose result requires capture_tcp_xyzrpy_mm_deg "
            "(SDK raw TCP at capture time, mm + deg)."
        )

    handeye = load_handeye_matrix(handeye_path or DEFAULT_HANDEYE_MATRIX_PATH)
    overlay = load_point_cloud_overlay_config(
        overlay_config_path or POINT_CLOUD_OVERLAY_CONFIG_PATH
    )
    cam_flip = camera_flip_homogeneous_matrix(overlay)
    t_b_e = homogeneous_from_xyzrpy(tcp, angle_unit="deg")
    transform = (
        t_b_e
        @ handeye
        @ cam_flip
        @ np.asarray(pose_result.transform_4x4, dtype=float)
    )
    transform, mesh_scale_signs = _properize_reflection_for_mujoco_mesh(
        transform,
        overlay.camera_signs,
    )
    if not _is_valid_rigid_transform(transform):
        raise ValueError("Composed STL→robot_base transform is not a valid rigid transform.")

    pos_mm, quat_wxyz = _matrix_to_pos_quat_wxyz(transform)
    return LoadedWorkpiecePoseResult(
        workpiece_id=pose_result.workpiece_id,
        workpiece_name=pose_result.workpiece_name,
        stl_path=pose_result.stl_path,
        frame="robot_base",
        transform_4x4=transform,
        pos_mm=pos_mm,
        quat_wxyz=quat_wxyz,
        registration=pose_result.registration,
        capture_tcp_xyzrpy_mm_deg=tcp,
        mesh_scale_signs=mesh_scale_signs,
        collision_enabled=pose_result.collision_enabled,
    )


def _properize_reflection_for_mujoco_mesh(
    matrix: np.ndarray,
    reflection_axes: np.ndarray,
) -> tuple[np.ndarray, tuple[float, float, float]]:
    """Convert an improper rigid map into a proper body transform + mesh axis mirror.

    ``camera_flip_*`` is a reflection in camera frame. Composed with hand-eye it can
    yield det(R) < 0, which cannot be represented by a MuJoCo body quaternion alone.
    The reflection is absorbed into ``mesh scale`` sign(s) instead.
    """
    result = np.asarray(matrix, dtype=float).copy()
    rotation = result[:3, :3]
    mesh_signs = np.ones(3, dtype=float)
    if np.linalg.det(rotation) >= 0.0:
        return result, (1.0, 1.0, 1.0)

    axes = np.asarray(reflection_axes, dtype=float).reshape(3)
    flipped = False
    for axis in (2, 1, 0):
        if axes[axis] < 0.0:
            rotation[:, axis] *= -1.0
            mesh_signs[axis] *= -1.0
            flipped = True
            break
    if not flipped:
        rotation[:, 2] *= -1.0
        mesh_signs[2] *= -1.0
    result[:3, :3] = rotation
    return result, (float(mesh_signs[0]), float(mesh_signs[1]), float(mesh_signs[2]))


def _required(data: dict[str, Any], key: str) -> Any:
    if key not in data:
        raise ValueError(f"Pose result missing required field: {key}")
    return data[key]


def _float_list(value: Any, field: str, length: int) -> list[float]:
    if not isinstance(value, list) or len(value) != length:
        raise ValueError(f"Pose result {field} must be a list of length {length}.")
    values = [float(item) for item in value]
    if not np.isfinite(values).all():
        raise ValueError(f"Pose result {field} contains non-finite values.")
    return values


def _optional_tcp_pose(value: Any) -> tuple[float, float, float, float, float, float] | None:
    if value is None:
        return None
    values = _float_list(value, "capture_tcp_xyzrpy_mm_deg", 6)
    return (
        float(values[0]),
        float(values[1]),
        float(values[2]),
        float(values[3]),
        float(values[4]),
        float(values[5]),
    )


def _collision_enabled(value: Any) -> bool:
    if value is None:
        return True
    if not isinstance(value, dict):
        raise ValueError("Pose result simulation must contain an object.")
    raw = value.get("collision_enabled", True)
    if not isinstance(raw, bool):
        raise ValueError("Pose result simulation.collision_enabled must be a boolean.")
    return raw


def _matrix_to_pos_quat_wxyz(matrix: np.ndarray) -> tuple[list[float], list[float]]:
    arr = np.asarray(matrix, dtype=float)
    pos = [float(v) for v in arr[:3, 3].tolist()]
    quat = _rotation_matrix_to_quat_wxyz(arr[:3, :3])
    return pos, quat


def _rotation_matrix_to_quat_wxyz(rotation: np.ndarray) -> list[float]:
    r = np.asarray(rotation, dtype=float)
    trace = float(np.trace(r))
    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        w = 0.25 * s
        x = (r[2, 1] - r[1, 2]) / s
        y = (r[0, 2] - r[2, 0]) / s
        z = (r[1, 0] - r[0, 1]) / s
    elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
        s = math.sqrt(1.0 + r[0, 0] - r[1, 1] - r[2, 2]) * 2.0
        w = (r[2, 1] - r[1, 2]) / s
        x = 0.25 * s
        y = (r[0, 1] + r[1, 0]) / s
        z = (r[0, 2] + r[2, 0]) / s
    elif r[1, 1] > r[2, 2]:
        s = math.sqrt(1.0 + r[1, 1] - r[0, 0] - r[2, 2]) * 2.0
        w = (r[0, 2] - r[2, 0]) / s
        x = (r[0, 1] + r[1, 0]) / s
        y = 0.25 * s
        z = (r[1, 2] + r[2, 1]) / s
    else:
        s = math.sqrt(1.0 + r[2, 2] - r[0, 0] - r[1, 1]) * 2.0
        w = (r[1, 0] - r[0, 1]) / s
        x = (r[0, 2] + r[2, 0]) / s
        y = (r[1, 2] + r[2, 1]) / s
        z = 0.25 * s

    quat = np.array([w, x, y, z], dtype=float)
    quat /= max(float(np.linalg.norm(quat)), 1e-12)
    if quat[0] < 0.0:
        quat *= -1.0
    return [float(v) for v in quat.tolist()]


def _registration_metrics(value: Any) -> WorkpieceRegistrationMetrics:
    if not isinstance(value, dict):
        raise ValueError("Pose result registration must contain an object.")
    return WorkpieceRegistrationMetrics(
        coarse_method=str(_required(value, "coarse_method")),
        fine_method=str(_required(value, "fine_method")),
        fitness=float(_required(value, "fitness")),
        rmse_mm=float(_required(value, "rmse_mm")),
        source_point_count=int(_required(value, "source_point_count")),
        sampled_stl_point_count=int(_required(value, "sampled_stl_point_count")),
        duration_ms=int(_required(value, "duration_ms")),
    )


def _is_valid_rigid_transform(matrix: np.ndarray, atol: float = 1e-6) -> bool:
    if matrix.shape != (4, 4):
        return False
    if not np.isfinite(matrix).all():
        return False
    if not np.allclose(matrix[3, :], np.array([0.0, 0.0, 0.0, 1.0]), atol=atol):
        return False
    rotation = matrix[:3, :3]
    if not np.allclose(rotation.T @ rotation, np.eye(3), atol=atol):
        return False
    return bool(np.isclose(np.linalg.det(rotation), 1.0, atol=atol))
