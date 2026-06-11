from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass, replace

import numpy as np

from .weld_pose_geometry import FilletPoseParameters, build_fillet_frame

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
    work_angle_deg: float = 0.0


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
    face = max(face_candidates, key=lambda vec: abs(float(np.dot(vec, tangent))))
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
    reference_rotmat: np.ndarray | None = None,
) -> np.ndarray:
    """Direction from seam toward TCP along tool +Z."""
    _ = reference_rotmat
    return weld_torch_axis_world(weld_rotmat)


def weld_tcp_target_position_m(
    seam_point_m: np.ndarray,
    target_rotmat: np.ndarray,
    reference_rotmat: np.ndarray | None = None,
    tcp_clearance_m: float = 0.0,
) -> np.ndarray:
    """Offset the seam point along the weld torch standoff direction."""
    _ = reference_rotmat
    point = np.asarray(seam_point_m, dtype=np.float64).reshape(3)
    clearance = max(float(tcp_clearance_m), 0.0)
    if clearance <= 0.0:
        return point.copy()
    standoff = weld_torch_axis_world(np.asarray(target_rotmat, dtype=np.float64).reshape(3, 3))
    return point + standoff * clearance


def iter_standoff_target_positions(
    base_point_m: np.ndarray,
    target_rotmat: np.ndarray,
    reference_rotmat: np.ndarray | None = None,
    *,
    extra_offsets_m: tuple[float, ...],
) -> Iterator[np.ndarray]:
    """Yield target points shifted farther along the torch standoff direction."""
    _ = reference_rotmat
    point = np.asarray(base_point_m, dtype=np.float64).reshape(3)
    standoff = weld_torch_axis_world(np.asarray(target_rotmat, dtype=np.float64).reshape(3, 3))
    for offset in extra_offsets_m:
        yield point + standoff * max(float(offset), 0.0)


def rotmat_signature(rotmat: np.ndarray) -> tuple[float, ...]:
    return tuple(np.round(np.asarray(rotmat, dtype=np.float64).reshape(-1), 4))


def rotmat_geodesic_degrees(
    left: np.ndarray,
    right: np.ndarray,
) -> float:
    """Return the rotation angle (degrees) between two orientations."""
    if _Rotation is None:
        left_rot = np.asarray(left, dtype=np.float64).reshape(3, 3)
        right_rot = np.asarray(right, dtype=np.float64).reshape(3, 3)
        delta = right_rot @ left_rot.T
        trace = float(np.clip((np.trace(delta) - 1.0) * 0.5, -1.0, 1.0))
        return float(np.degrees(np.arccos(trace)))
    left_rot = _Rotation.from_matrix(np.asarray(left, dtype=np.float64).reshape(3, 3))
    right_rot = _Rotation.from_matrix(np.asarray(right, dtype=np.float64).reshape(3, 3))
    return float(np.degrees((right_rot * left_rot.inv()).magnitude()))


def _disambiguate_bisector_z(
    z_axis: np.ndarray,
    pose_guide: WeldPoseGuide,
) -> np.ndarray:
    """Pick the exterior bisector hemisphere from face normals when available."""
    normal_a = (
        _unit_vector(np.asarray(pose_guide.normal_a_m, dtype=np.float64))
        if pose_guide.normal_a_m is not None
        else None
    )
    normal_b = (
        _unit_vector(np.asarray(pose_guide.normal_b_m, dtype=np.float64))
        if pose_guide.normal_b_m is not None
        else None
    )
    if normal_a is None or normal_b is None:
        return z_axis
    if float(np.dot(z_axis, normal_a)) < 0.0 and float(np.dot(z_axis, normal_b)) < 0.0:
        return -z_axis
    return z_axis


def _order_rotmat_candidates_for_continuity(
    candidates: list[np.ndarray],
    *,
    previous_rotmat: np.ndarray | None,
    nominal_rotmat: np.ndarray | None,
) -> list[np.ndarray]:
    if not candidates:
        return []

    unique: list[np.ndarray] = []
    seen: set[tuple[float, ...]] = set()
    for rotmat in candidates:
        signature = rotmat_signature(rotmat)
        if signature in seen:
            continue
        seen.add(signature)
        unique.append(np.asarray(rotmat, dtype=np.float64).reshape(3, 3).copy())

    if previous_rotmat is None:
        return unique

    prev = np.asarray(previous_rotmat, dtype=np.float64).reshape(3, 3)
    continuity_pool: list[np.ndarray] = []
    continuity_seen: set[tuple[float, ...]] = set()

    def append(rotmat: np.ndarray | None) -> None:
        if rotmat is None:
            return
        signature = rotmat_signature(rotmat)
        if signature in continuity_seen:
            return
        continuity_seen.add(signature)
        continuity_pool.append(np.asarray(rotmat, dtype=np.float64).reshape(3, 3).copy())

    append(prev)
    if nominal_rotmat is not None:
        for alpha in (0.25, 0.5, 0.75, 1.0):
            append(_slerp_rotmat(prev, nominal_rotmat, alpha))
    append(nominal_rotmat)

    for rotmat in unique:
        append(rotmat)

    continuity_pool.sort(key=lambda rotmat: rotmat_geodesic_degrees(prev, rotmat))
    return continuity_pool


def _order_rotmat_candidates_for_standoff_side(
    candidates: list[np.ndarray],
    preferred_standoff_m: np.ndarray | None,
) -> list[np.ndarray]:
    preferred = (
        _unit_vector(np.asarray(preferred_standoff_m, dtype=np.float64))
        if preferred_standoff_m is not None
        else None
    )
    if preferred is None:
        return candidates

    indexed = list(enumerate(candidates))

    def score(item: tuple[int, np.ndarray]) -> tuple[int, float, int]:
        index, rotmat = item
        standoff = weld_standoff_direction(rotmat)
        dot = float(np.dot(standoff, preferred))
        return (0 if dot >= 0.0 else 1, -dot, index)

    indexed.sort(key=score)
    return [rotmat for _, rotmat in indexed]


def _roll_rotmat_about_tool_z(rotmat: np.ndarray, roll_deg: float) -> np.ndarray:
    rot = np.asarray(rotmat, dtype=np.float64).reshape(3, 3)
    z_axis = rot[:, 2]
    x_axis = rot[:, 0]
    y_axis = rot[:, 1]
    c = math.cos(math.radians(float(roll_deg)))
    s = math.sin(math.radians(float(roll_deg)))
    return np.column_stack([c * x_axis + s * y_axis, -s * x_axis + c * y_axis, z_axis])


def _align_roll_to_reference(
    rotmat: np.ndarray,
    reference_rotmat: np.ndarray | None,
) -> np.ndarray:
    if reference_rotmat is None:
        return np.asarray(rotmat, dtype=np.float64).reshape(3, 3)
    rot = np.asarray(rotmat, dtype=np.float64).reshape(3, 3)
    ref = np.asarray(reference_rotmat, dtype=np.float64).reshape(3, 3)
    z_axis = _unit_vector(rot[:, 2])
    if z_axis is None:
        return rot
    ref_x = ref[:, 0] - np.dot(ref[:, 0], z_axis) * z_axis
    ref_x = _unit_vector(ref_x)
    if ref_x is None:
        return rot
    current_x = rot[:, 0] - np.dot(rot[:, 0], z_axis) * z_axis
    current_x = _unit_vector(current_x)
    if current_x is None:
        return rot
    sin_angle = float(np.dot(np.cross(current_x, ref_x), z_axis))
    cos_angle = float(np.dot(current_x, ref_x))
    angle_deg = math.degrees(math.atan2(sin_angle, cos_angle))
    return _roll_rotmat_about_tool_z(rot, angle_deg)


def _tilt_rotmat_about_tangent_axis(
    rotmat: np.ndarray,
    *,
    tangent_axis: str,
    tilt_deg: float,
) -> np.ndarray:
    rot = np.asarray(rotmat, dtype=np.float64).reshape(3, 3)
    axis = tangent_axis.strip().lower()
    angle = math.radians(float(tilt_deg))
    if axis == "y":
        return rot @ _rot_y(angle)
    return rot @ _rot_x(angle)


def _flip_rotmat_standoff_about_tangent_axis(
    rotmat: np.ndarray,
    *,
    tangent_axis: str,
) -> np.ndarray:
    rot = np.asarray(rotmat, dtype=np.float64).reshape(3, 3)
    if tangent_axis.strip().lower() == "y":
        return rot @ _rot_y(math.pi)
    return rot @ _rot_x(math.pi)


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
    reference_rotmat: np.ndarray | None = None,
    previous_rotmat: np.ndarray | None = None,
    preferred_standoff_m: np.ndarray | None = None,
    tangent_tilt_degrees: tuple[float, ...] = (15.0, -15.0, 30.0, -30.0, 45.0, -45.0),
    tool_roll_degrees: tuple[float, ...] = (),
) -> Iterator[np.ndarray]:
    """Yield weld rotmat candidates from nominal pose toward safer fallbacks."""
    _ = reference_rotmat
    collected: list[np.ndarray] = []

    def collect(rotmat: np.ndarray | None) -> None:
        if rotmat is None:
            return
        collected.append(np.asarray(rotmat, dtype=np.float64).reshape(3, 3).copy())
        if preferred_standoff_m is not None:
            collected.append(
                _flip_rotmat_standoff_about_tangent_axis(
                    rotmat,
                    tangent_axis=pose_guide.tangent_axis,
                )
            )

    ideal = nominal_fillet_weld_rotmat(
        seam_tangent_m=seam_tangent_m,
        pose_guide=pose_guide,
        reference_rotmat=reference_rotmat,
    )
    collect(ideal)

    base_travel = float(pose_guide.travel_angle_deg)
    for scale in (0.75, 0.5, 0.25, 0.0):
        if scale >= 1.0 - 1e-9:
            continue
        guide = replace(pose_guide, travel_angle_deg=base_travel * scale)
        collect(
            nominal_fillet_weld_rotmat(
                seam_tangent_m=seam_tangent_m,
                pose_guide=guide,
                reference_rotmat=reference_rotmat,
            )
        )

    if ideal is not None:
        for tilt_deg in tangent_tilt_degrees:
            tilted = _tilt_rotmat_about_tangent_axis(
                ideal,
                tangent_axis=pose_guide.tangent_axis,
                tilt_deg=tilt_deg,
            )
            collect(tilted)
            for roll_deg in tool_roll_degrees:
                collect(_roll_rotmat_about_tool_z(tilted, roll_deg))
        for roll_deg in tool_roll_degrees:
            collect(_roll_rotmat_about_tool_z(ideal, roll_deg))

    ordered = _order_rotmat_candidates_for_continuity(
        collected,
        previous_rotmat=previous_rotmat,
        nominal_rotmat=ideal,
    )
    ordered = _order_rotmat_candidates_for_standoff_side(
        ordered,
        preferred_standoff_m,
    )
    yield from ordered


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
    """Build a torch pose for a fillet weld."""
    z_axis = resolve_pose_bisector_axis(pose_guide)
    if z_axis is None:
        return None
    z_axis = _disambiguate_bisector_z(z_axis, pose_guide)
    rot = build_fillet_frame(
        seam_tangent_m=seam_tangent_m,
        approach_axis_m=z_axis,
        params=FilletPoseParameters(
            tangent_axis=pose_guide.tangent_axis,
            travel_angle_deg=pose_guide.travel_angle_deg,
            work_angle_deg=pose_guide.work_angle_deg,
        ),
    )
    if rot is None:
        return None
    return _align_roll_to_reference(rot, reference_rotmat)
