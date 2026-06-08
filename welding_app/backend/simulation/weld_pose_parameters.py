from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np


def _default_axis() -> np.ndarray:
    return np.array([0.0, 0.0, 1.0], dtype=np.float64)


@dataclass(frozen=True)
class WeldPoseParameters:
    tcp_clearance_m: float = 0.002
    seam_direction_sign: int = 1
    torch_roll_deg: float = 0.0
    travel_angle_deg: float = 45.0
    work_angle_deg: float = 45.0
    torch_axis_local: np.ndarray = field(default_factory=_default_axis)


def load_weld_pose_parameters(path: Path | str) -> WeldPoseParameters:
    config_path = Path(path)
    if not config_path.is_file():
        return WeldPoseParameters()
    data = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Weld pose parameter file must contain an object.")
    return WeldPoseParameters(
        tcp_clearance_m=float(data.get("tcp_clearance_mm", 2.0)) * 0.001,
        seam_direction_sign=-1 if int(data.get("seam_direction_sign", 1)) < 0 else 1,
        torch_roll_deg=float(data.get("torch_roll_deg", 0.0)),
        travel_angle_deg=float(data.get("travel_angle_deg", 45.0)),
        work_angle_deg=float(data.get("work_angle_deg", 45.0)),
        torch_axis_local=_unit_vector(
            np.asarray(data.get("torch_axis_local", [0.0, 0.0, 1.0]), dtype=np.float64),
            fallback=_default_axis(),
        ),
    )


def compute_weld_target_rotmat(
    *,
    seam_tangent_m: np.ndarray,
    reference_rotmat: np.ndarray,
    params: WeldPoseParameters,
) -> np.ndarray:
    seam_x = _unit_vector(
        np.asarray(seam_tangent_m, dtype=np.float64) * float(params.seam_direction_sign),
        fallback=np.array([1.0, 0.0, 0.0], dtype=np.float64),
    )
    reference = np.asarray(reference_rotmat, dtype=np.float64).reshape(3, 3)
    torch_z = reference @ _unit_vector(params.torch_axis_local, fallback=_default_axis())
    torch_z = torch_z - np.dot(torch_z, seam_x) * seam_x
    torch_z = _unit_vector(torch_z, fallback=np.array([0.0, 0.0, 1.0], dtype=np.float64))
    seam_y = _unit_vector(np.cross(torch_z, seam_x), fallback=np.array([0.0, 1.0, 0.0]))
    torch_z = _unit_vector(np.cross(seam_x, seam_y), fallback=torch_z)

    base = np.column_stack([seam_x, seam_y, torch_z])
    local_adjust = (
        _rot_x(math.radians(params.work_angle_deg))
        @ _rot_y(math.radians(params.travel_angle_deg))
        @ _rot_z(math.radians(params.torch_roll_deg))
    )
    tilted = base @ local_adjust
    seam_y_raw = tilted[:, 1] - np.dot(tilted[:, 1], seam_x) * seam_x
    seam_y_adj = _unit_vector(seam_y_raw, fallback=seam_y)
    torch_z_adj = _unit_vector(np.cross(seam_x, seam_y_adj), fallback=torch_z)
    return np.column_stack([seam_x, seam_y_adj, torch_z_adj])


def interpolate_rotmat(
    start_rotmat: np.ndarray,
    end_rotmat: np.ndarray,
    alpha: float,
) -> np.ndarray:
    """Spherical linear interpolation between two rotation matrices."""
    t = float(np.clip(alpha, 0.0, 1.0))
    start = np.asarray(start_rotmat, dtype=np.float64).reshape(3, 3)
    end = np.asarray(end_rotmat, dtype=np.float64).reshape(3, 3)
    if t <= 0.0:
        return start.copy()
    if t >= 1.0:
        return end.copy()
    try:
        from scipy.spatial.transform import Rotation, Slerp
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("需要 scipy 才能做姿态插值；请安装 scipy。") from exc
    key_rots = Rotation.from_matrix(np.stack([start, end], axis=0))
    slerp = Slerp([0.0, 1.0], key_rots)
    return np.asarray(slerp([t]).as_matrix()[0], dtype=np.float64)


def torch_axis_world(
    target_rotmat: np.ndarray,
    params: WeldPoseParameters,
) -> np.ndarray:
    axis = np.asarray(target_rotmat, dtype=np.float64).reshape(3, 3) @ _unit_vector(
        params.torch_axis_local,
        fallback=_default_axis(),
    )
    return _unit_vector(axis, fallback=np.array([0.0, 0.0, 1.0], dtype=np.float64))


def standoff_direction_from_reference(
    weld_rotmat: np.ndarray,
    reference_rotmat: np.ndarray,
    params: WeldPoseParameters,
) -> np.ndarray:
    """Direction from seam toward TCP, aligned with the photo-pose retract side."""
    weld_axis = torch_axis_world(weld_rotmat, params)
    ref_axis = torch_axis_world(reference_rotmat, params)
    if float(np.dot(weld_axis, ref_axis)) >= 0.0:
        return weld_axis
    return -weld_axis


def target_with_tcp_clearance(
    *,
    point_m: np.ndarray,
    target_rotmat: np.ndarray,
    params: WeldPoseParameters,
    reference_rotmat: np.ndarray,
) -> np.ndarray:
    """Retract TCP from the seam point on the same side as the photo pose."""
    point = np.asarray(point_m, dtype=np.float64).reshape(3)
    standoff = standoff_direction_from_reference(
        target_rotmat,
        reference_rotmat,
        params,
    )
    return point + standoff * float(params.tcp_clearance_m)


def weld_approach_point_m(
    *,
    seam_point_m: np.ndarray,
    seam_tangent_m: np.ndarray,
    reference_rotmat: np.ndarray,
    params: WeldPoseParameters,
    approach_offset_m: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return approach position and weld rotmat aligned with the seam endpoint."""
    weld_rot = compute_weld_target_rotmat(
        seam_tangent_m=seam_tangent_m,
        reference_rotmat=reference_rotmat,
        params=params,
    )
    standoff = standoff_direction_from_reference(weld_rot, reference_rotmat, params)
    offset = max(float(approach_offset_m), 0.0)
    total_standoff = float(params.tcp_clearance_m) + offset
    approach_pos = np.asarray(seam_point_m, dtype=np.float64).reshape(3) + standoff * total_standoff
    return approach_pos, weld_rot


def _unit_vector(vector: np.ndarray, *, fallback: np.ndarray) -> np.ndarray:
    arr = np.asarray(vector, dtype=np.float64).reshape(-1)[:3]
    norm = float(np.linalg.norm(arr))
    if norm > 1e-12:
        return arr / norm
    fb = np.asarray(fallback, dtype=np.float64).reshape(3)
    return fb / max(float(np.linalg.norm(fb)), 1e-12)


def _rot_x(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def _rot_y(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def _rot_z(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
