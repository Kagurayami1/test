from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass, replace

import numpy as np

try:
    from scipy.spatial.transform import Rotation as _Rotation
    from scipy.spatial.transform import Slerp as _Slerp
except Exception:  # noqa: BLE001
    _Rotation = None
    _Slerp = None


@dataclass(frozen=True)
class WeldPoseGuide:
    tangent_axis: str
    normal_a_m: np.ndarray | None = None
    normal_b_m: np.ndarray | None = None
    bisector_m: np.ndarray | None = None
    travel_angle_deg: float = 0.0


def _unit_vector(vector: np.ndarray, *, fallback: np.ndarray | None = None) -> np.ndarray | None:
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


def resolve_pose_bisector_axis(pose_guide: WeldPoseGuide) -> np.ndarray | None:
    """Return the usable angle-bisector axis for a weld pose guide."""
    if pose_guide.bisector_m is not None:
        z_axis = _unit_vector(np.asarray(pose_guide.bisector_m, dtype=np.float64))
        if z_axis is not None:
            return z_axis
    if pose_guide.normal_a_m is not None and pose_guide.normal_b_m is not None:
        normal_a = _unit_vector(np.asarray(pose_guide.normal_a_m, dtype=np.float64))
        normal_b = _unit_vector(np.asarray(pose_guide.normal_b_m, dtype=np.float64))
        if normal_a is not None and normal_b is not None:
            return _unit_vector(normal_a + normal_b)
    return None


def infer_pose_bisector_axis(
    normal_a_m: np.ndarray,
    normal_b_m: np.ndarray,
    seam_tangent_m: np.ndarray,
) -> np.ndarray | None:
    """Infer a 45° bisector when face normals oppose and cannot be summed."""
    normal_a = _unit_vector(np.asarray(normal_a_m, dtype=np.float64))
    normal_b = _unit_vector(np.asarray(normal_b_m, dtype=np.float64))
    if normal_a is None or normal_b is None:
        return None
    summed = _unit_vector(normal_a + normal_b)
    if summed is not None:
        return summed

    tangent = _unit_vector(np.asarray(seam_tangent_m, dtype=np.float64))
    if tangent is None:
        return None

    face_candidates = [normal_a, normal_b, -normal_a, -normal_b]
    face = max(face_candidates, key=lambda vec: abs(float(vec[2])))
    lateral = _unit_vector(np.cross(face, tangent))
    if lateral is None:
        lateral = _unit_vector(np.cross(face, _orthogonal_to(face)))
    if lateral is None:
        return None
    if float(np.dot(lateral, normal_a)) < 0.0 and float(np.dot(lateral, normal_b)) < 0.0:
        lateral = -lateral
    return _unit_vector(face + lateral)


def weld_pose_guide_is_usable(pose_guide: WeldPoseGuide) -> bool:
    return resolve_pose_bisector_axis(pose_guide) is not None


def weld_torch_axis_world(weld_rotmat: np.ndarray) -> np.ndarray:
    axis = np.asarray(weld_rotmat, dtype=np.float64).reshape(3, 3)[:, 2]
    unit = _unit_vector(axis)
    if unit is None:
        return np.array([0.0, 0.0, 1.0], dtype=np.float64)
    return unit


def weld_standoff_direction(
    weld_rotmat: np.ndarray,
    reference_rotmat: np.ndarray,
) -> np.ndarray:
    """Direction from seam toward TCP, on the same side as the photo pose retract."""
    weld_axis = weld_torch_axis_world(weld_rotmat)
    ref_axis = weld_torch_axis_world(reference_rotmat)
    if float(np.dot(weld_axis, ref_axis)) >= 0.0:
        return weld_axis
    return -weld_axis


def weld_tcp_target_position_m(
    seam_point_m: np.ndarray,
    target_rotmat: np.ndarray,
    reference_rotmat: np.ndarray,
    tcp_clearance_m: float,
) -> np.ndarray:
    """Offset the seam point along the weld torch standoff direction."""
    point = np.asarray(seam_point_m, dtype=np.float64).reshape(3)
    clearance = max(float(tcp_clearance_m), 0.0)
    if clearance <= 0.0:
        return point.copy()
    standoff = weld_standoff_direction(
        np.asarray(target_rotmat, dtype=np.float64).reshape(3, 3),
        np.asarray(reference_rotmat, dtype=np.float64).reshape(3, 3),
    )
    return point + standoff * clearance


def rotmat_signature(rotmat: np.ndarray) -> tuple[float, ...]:
    return tuple(np.round(np.asarray(rotmat, dtype=np.float64).reshape(-1), 4))


def _roll_rotmat_about_tool_z(rotmat: np.ndarray, roll_deg: float) -> np.ndarray:
    rot = np.asarray(rotmat, dtype=np.float64).reshape(3, 3)
    z_axis = rot[:, 2]
    x_axis = rot[:, 0]
    y_axis = rot[:, 1]
    c = math.cos(math.radians(float(roll_deg)))
    s = math.sin(math.radians(float(roll_deg)))
    return np.column_stack([c * x_axis + s * y_axis, -s * x_axis + c * y_axis, z_axis])


def _slerp_rotmat(
    start_rotmat: np.ndarray,
    end_rotmat: np.ndarray,
    alpha: float,
) -> np.ndarray | None:
    if _Rotation is None or _Slerp is None:
        return None
    t = float(np.clip(alpha, 0.0, 1.0))
    start = np.asarray(start_rotmat, dtype=np.float64).reshape(3, 3)
    end = np.asarray(end_rotmat, dtype=np.float64).reshape(3, 3)
    if t <= 0.0:
        return start.copy()
    if t >= 1.0:
        return end.copy()
    key_rots = _Rotation.from_matrix(np.stack([start, end], axis=0))
    slerp = _Slerp([0.0, 1.0], key_rots)
    return np.asarray(slerp([t]).as_matrix()[0], dtype=np.float64)


def nominal_fillet_weld_rotmat(
    *,
    seam_tangent_m: np.ndarray,
    pose_guide: WeldPoseGuide,
    reference_rotmat: np.ndarray | None = None,
) -> np.ndarray | None:
    """Target fillet pose from seam geometry (not collision-aware)."""
    return compute_fillet_weld_rotmat(
        seam_tangent_m=seam_tangent_m,
        pose_guide=pose_guide,
        reference_rotmat=reference_rotmat,
    )


def iter_adaptive_weld_rotmat_candidates(
    *,
    seam_tangent_m: np.ndarray,
    pose_guide: WeldPoseGuide,
    reference_rotmat: np.ndarray,
) -> Iterator[np.ndarray]:
    """Yield weld rotmat candidates from nominal pose toward safer fallbacks."""
    seen: set[tuple[float, ...]] = set()

    def emit(rotmat: np.ndarray | None) -> Iterator[np.ndarray]:
        if rotmat is None:
            return
        signature = rotmat_signature(rotmat)
        if signature in seen:
            return
        seen.add(signature)
        yield np.asarray(rotmat, dtype=np.float64).reshape(3, 3).copy()

    ideal = nominal_fillet_weld_rotmat(
        seam_tangent_m=seam_tangent_m,
        pose_guide=pose_guide,
        reference_rotmat=reference_rotmat,
    )
    yield from emit(ideal)

    base_travel = float(pose_guide.travel_angle_deg)
    for scale in (0.75, 0.5, 0.25, 0.0):
        if scale >= 1.0 - 1e-9:
            continue
        guide = replace(pose_guide, travel_angle_deg=base_travel * scale)
        yield from emit(
            nominal_fillet_weld_rotmat(
                seam_tangent_m=seam_tangent_m,
                pose_guide=guide,
                reference_rotmat=reference_rotmat,
            )
        )

    if ideal is not None:
        for roll_deg in (12.0, -12.0, 24.0, -24.0, 36.0, -36.0):
            yield from emit(_roll_rotmat_about_tool_z(ideal, roll_deg))
        for alpha in (0.82, 0.64, 0.46, 0.28):
            yield from emit(_slerp_rotmat(reference_rotmat, ideal, alpha))

    yield from emit(np.asarray(reference_rotmat, dtype=np.float64).reshape(3, 3).copy())


def weld_endpoint_pose_at_rotmat(
    *,
    seam_point_m: np.ndarray,
    weld_rotmat: np.ndarray,
    reference_rotmat: np.ndarray,
    approach_offset_m: float,
    tcp_clearance_m: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Build approach/retreat TCP pose from a chosen weld rotmat."""
    rot = np.asarray(weld_rotmat, dtype=np.float64).reshape(3, 3)
    standoff = weld_standoff_direction(rot, reference_rotmat)
    offset = max(float(approach_offset_m), 0.0)
    total_standoff = float(tcp_clearance_m) + offset
    point = np.asarray(seam_point_m, dtype=np.float64).reshape(3) + standoff * total_standoff
    return point, rot


def weld_approach_retreat_pose_at_seam_point(
    *,
    seam_point_m: np.ndarray,
    seam_tangent_m: np.ndarray,
    pose_guide: WeldPoseGuide,
    reference_rotmat: np.ndarray,
    approach_offset_m: float,
    tcp_clearance_m: float = 0.0,
) -> tuple[np.ndarray, np.ndarray] | None:
    """Return retreat/approach TCP position and rotmat aligned with the seam endpoint."""
    weld_rot = nominal_fillet_weld_rotmat(
        seam_tangent_m=seam_tangent_m,
        pose_guide=pose_guide,
        reference_rotmat=reference_rotmat,
    )
    if weld_rot is None:
        return None
    return weld_endpoint_pose_at_rotmat(
        seam_point_m=seam_point_m,
        weld_rotmat=weld_rot,
        reference_rotmat=reference_rotmat,
        approach_offset_m=approach_offset_m,
        tcp_clearance_m=tcp_clearance_m,
    )


def weld_pose_guide_unusable_reason(pose_guide: WeldPoseGuide) -> str:
    if pose_guide.bisector_m is not None:
        if resolve_pose_bisector_axis(pose_guide) is not None:
            return ""
        return "角平分法向无效或为零向量"
    if pose_guide.normal_a_m is None or pose_guide.normal_b_m is None:
        return "缺少两面法向，且未提供有效角平分法向"
    normal_a = _unit_vector(np.asarray(pose_guide.normal_a_m, dtype=np.float64))
    normal_b = _unit_vector(np.asarray(pose_guide.normal_b_m, dtype=np.float64))
    if normal_a is None or normal_b is None:
        return "两面法向无效或为零向量"
    if _unit_vector(normal_a + normal_b) is None:
        return "两面法向相反或退化，无法计算角平分方向"
    return ""


def compute_fillet_weld_rotmat(
    *,
    seam_tangent_m: np.ndarray,
    pose_guide: WeldPoseGuide,
    reference_rotmat: np.ndarray | None = None,
) -> np.ndarray | None:
    """Build a torch pose for a fillet weld.

    Base pose:
    - tool Z is the two-face angle bisector
    - tool X or Y follows the weld tangent
    - the remaining axis is built by cross product

    Travel angle is then applied by tilting tool Z toward the weld tangent.
    """
    z_axis = resolve_pose_bisector_axis(pose_guide)
    if z_axis is None:
        return None

    if reference_rotmat is not None:
        ref_z = np.asarray(reference_rotmat, dtype=np.float64).reshape(3, 3)[:, 2]
        if float(np.dot(z_axis, ref_z)) < 0.0:
            z_axis = -z_axis

    tangent = _unit_vector(np.asarray(seam_tangent_m, dtype=np.float64))
    if tangent is None:
        return None
    tangent = tangent - np.dot(tangent, z_axis) * z_axis
    tangent = _unit_vector(tangent, fallback=_orthogonal_to(z_axis))
    if tangent is None:
        return None

    tangent_axis = pose_guide.tangent_axis.strip().lower()
    if tangent_axis == "y":
        y_axis = tangent
        x_axis = _unit_vector(np.cross(y_axis, z_axis), fallback=_orthogonal_to(z_axis))
        if x_axis is None:
            return None
        y_axis = _unit_vector(np.cross(z_axis, x_axis), fallback=y_axis)
        base = np.column_stack([x_axis, y_axis, z_axis])
        return base @ _rot_x(-math.radians(float(pose_guide.travel_angle_deg)))

    x_axis = tangent
    y_axis = _unit_vector(np.cross(z_axis, x_axis), fallback=_orthogonal_to(z_axis))
    if y_axis is None:
        return None
    x_axis = _unit_vector(np.cross(y_axis, z_axis), fallback=x_axis)
    base = np.column_stack([x_axis, y_axis, z_axis])
    return base @ _rot_y(math.radians(float(pose_guide.travel_angle_deg)))
