from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from welding_app.backend.simulation.workpiece_pose_runtime import (
    workpiece_transform_matrix_in_mujoco,
)
from welding_app.backend.simulation.weld_pose import (
    WeldPoseGuide,
    infer_pose_bisector_axis,
    weld_pose_guide_is_usable,
    weld_pose_guide_unusable_reason,
)
from welding_app.backend.simulation.weld_point_cloud_geometry import (
    analyze_weld_geometry_from_point_cloud,
)
from welding_app.io.workpiece_alignment import stl_alignment_offset_mm, stl_axis_bounds
from welding_app.io.welds_catalog import WeldSeamDef
from welding_app.io.workpiece_pose_result import LoadedWorkpiecePoseResult


def transform_weld_points_to_sim(
    points_mm: np.ndarray,
    body_transform_m: np.ndarray,
    *,
    mesh_scale_signs: tuple[float, float, float] = (1.0, 1.0, 1.0),
    stl_alignment_offset_mm: np.ndarray | None = None,
    visibility_offset_m: np.ndarray | None = None,
) -> np.ndarray:
    points = np.asarray(points_mm, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3:
        raise ValueError("Weld points must be an Nx3 array.")

    transform = np.asarray(body_transform_m, dtype=float)
    if transform.shape != (4, 4):
        raise ValueError("Body transform must be a 4x4 matrix.")

    finite = np.isfinite(points).all(axis=1)
    points = points[finite]
    if len(points) < 2:
        return np.empty((0, 3), dtype=float)

    if stl_alignment_offset_mm is not None:
        offset = np.asarray(stl_alignment_offset_mm, dtype=float).reshape(3)
        points = points - offset

    signs = np.asarray(mesh_scale_signs, dtype=float).reshape(3)
    local_m = points * signs * 0.001
    if visibility_offset_m is not None:
        local_m = local_m + np.asarray(visibility_offset_m, dtype=float).reshape(3)
    homogeneous = np.c_[local_m, np.ones(len(local_m), dtype=float)]
    transformed = (transform @ homogeneous.T).T[:, :3]
    return transformed[np.isfinite(transformed).all(axis=1)]


def transform_weld_normal_to_sim(
    normal: np.ndarray | None,
    body_transform_m: np.ndarray,
    *,
    mesh_scale_signs: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> np.ndarray | None:
    if normal is None:
        return None
    vec = np.asarray(normal, dtype=float).reshape(3)
    if not np.isfinite(vec).all():
        return None
    signs = np.asarray(mesh_scale_signs, dtype=float).reshape(3)
    rot = np.asarray(body_transform_m, dtype=float).reshape(4, 4)[:3, :3]
    transformed = rot @ (vec * signs)
    norm = float(np.linalg.norm(transformed))
    if not np.isfinite(norm) or norm <= 1e-12:
        return None
    return transformed / norm


def transform_weld_direction_to_sim(
    direction: np.ndarray,
    body_transform_m: np.ndarray,
    *,
    mesh_scale_signs: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> np.ndarray | None:
    vec = np.asarray(direction, dtype=float).reshape(3)
    if not np.isfinite(vec).all():
        return None
    signs = np.asarray(mesh_scale_signs, dtype=float).reshape(3)
    rot = np.asarray(body_transform_m, dtype=float).reshape(4, 4)[:3, :3]
    transformed = rot @ (vec * signs)
    norm = float(np.linalg.norm(transformed))
    if not np.isfinite(norm) or norm <= 1e-12:
        return None
    return transformed / norm


def outward_visibility_offset_m(
    local_points_mm: np.ndarray,
    mesh_center_mm: np.ndarray,
    *,
    mesh_scale_signs: tuple[float, float, float] = (1.0, 1.0, 1.0),
    distance_m: float = 0.001,
) -> np.ndarray:
    points = np.asarray(local_points_mm, dtype=float)
    center = np.asarray(mesh_center_mm, dtype=float).reshape(3)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) == 0:
        return np.zeros(3, dtype=float)

    signs = np.asarray(mesh_scale_signs, dtype=float).reshape(3)
    line_center_m = points.mean(axis=0) * signs * 0.001
    mesh_center_m = center * signs * 0.001
    direction = line_center_m - mesh_center_m
    norm = float(np.linalg.norm(direction))
    if not np.isfinite(norm) or norm < 1e-9:
        return np.zeros(3, dtype=float)
    return direction / norm * float(distance_m)


def _mesh_center_mm(stl_path) -> np.ndarray:
    try:
        mins, maxs = stl_axis_bounds(stl_path)
        return (mins + maxs) * 0.5
    except Exception:
        return np.zeros(3, dtype=float)


def weld_lines_by_id_for_pose_result(
    pose_result: LoadedWorkpiecePoseResult,
    seams: Iterable[WeldSeamDef],
    *,
    visibility_offset_distance_m: float = 0.001,
) -> dict[str, np.ndarray]:
    body_transform_m = workpiece_transform_matrix_in_mujoco(pose_result)
    stl_offset = stl_alignment_offset_mm(pose_result.stl_path)
    mesh_center = _mesh_center_mm(pose_result.stl_path)
    result: dict[str, np.ndarray] = {}
    for seam in seams:
        local_points = np.asarray(seam.points, dtype=float)
        if stl_offset is not None:
            local_points = local_points - np.asarray(stl_offset, dtype=float).reshape(3)
        visibility_offset = None
        if visibility_offset_distance_m > 0.0:
            visibility_offset = outward_visibility_offset_m(
                local_points,
                mesh_center,
                mesh_scale_signs=pose_result.mesh_scale_signs,
                distance_m=visibility_offset_distance_m,
            )
        line = transform_weld_points_to_sim(
            seam.points,
            body_transform_m,
            mesh_scale_signs=pose_result.mesh_scale_signs,
            stl_alignment_offset_mm=stl_offset,
            visibility_offset_m=visibility_offset,
        )
        if len(line) >= 2:
            result[seam.weld_id] = line
    return result


def weld_pose_guide_catalog_for_pose_result(
    pose_result: LoadedWorkpiecePoseResult,
    seams: Iterable[WeldSeamDef],
    *,
    tangent_axis: str = "x",
    travel_angle_deg: float = 0.0,
) -> tuple[dict[str, WeldPoseGuide], dict[str, str]]:
    body_transform_m = workpiece_transform_matrix_in_mujoco(pose_result)
    guides: dict[str, WeldPoseGuide] = {}
    skipped: dict[str, str] = {}
    for seam in seams:
        normal_a = transform_weld_normal_to_sim(
            seam.face_normal_a,
            body_transform_m,
            mesh_scale_signs=pose_result.mesh_scale_signs,
        )
        normal_b = transform_weld_normal_to_sim(
            seam.face_normal_b,
            body_transform_m,
            mesh_scale_signs=pose_result.mesh_scale_signs,
        )
        bisector = transform_weld_normal_to_sim(
            seam.bisector_normal_45deg,
            body_transform_m,
            mesh_scale_signs=pose_result.mesh_scale_signs,
        )
        if bisector is None and (normal_a is None or normal_b is None):
            skipped[seam.weld_id] = "缺少两面法向，且未提供有效角平分法向"
            continue
        guide_bisector = bisector
        guide = WeldPoseGuide(
            tangent_axis=tangent_axis,
            normal_a_m=normal_a,
            normal_b_m=normal_b,
            bisector_m=guide_bisector,
            travel_angle_deg=travel_angle_deg,
        )
        if not weld_pose_guide_is_usable(guide):
            local_points = np.asarray(seam.points, dtype=float)
            if len(local_points) >= 2:
                tangent_sim = transform_weld_direction_to_sim(
                    local_points[1] - local_points[0],
                    body_transform_m,
                    mesh_scale_signs=pose_result.mesh_scale_signs,
                )
                if tangent_sim is not None and normal_a is not None and normal_b is not None:
                    inferred = infer_pose_bisector_axis(normal_a, normal_b, tangent_sim)
                    if inferred is not None:
                        guide = WeldPoseGuide(
                            tangent_axis=tangent_axis,
                            normal_a_m=normal_a,
                            normal_b_m=normal_b,
                            bisector_m=inferred,
                            travel_angle_deg=travel_angle_deg,
                        )
        if not weld_pose_guide_is_usable(guide):
            skipped[seam.weld_id] = weld_pose_guide_unusable_reason(guide)
            continue
        guides[seam.weld_id] = guide
    return guides, skipped


def weld_pose_guides_by_id_for_pose_result(
    pose_result: LoadedWorkpiecePoseResult,
    seams: Iterable[WeldSeamDef],
    *,
    tangent_axis: str = "x",
    travel_angle_deg: float = 0.0,
) -> dict[str, WeldPoseGuide]:
    guides, _ = weld_pose_guide_catalog_for_pose_result(
        pose_result,
        seams,
        tangent_axis=tangent_axis,
        travel_angle_deg=travel_angle_deg,
    )
    return guides


def weld_pose_guides_from_point_cloud_by_id(
    point_cloud_m: np.ndarray,
    weld_lines_by_id: dict[str, np.ndarray],
    *,
    tangent_axis: str = "x",
    travel_angle_deg: float = 0.0,
) -> tuple[dict[str, WeldPoseGuide], dict[str, str]]:
    """Infer weld pose guides from the registered/captured cloud in simulation frame."""
    guides: dict[str, WeldPoseGuide] = {}
    skipped: dict[str, str] = {}
    cloud = np.asarray(point_cloud_m, dtype=np.float64)
    if cloud.ndim != 2 or cloud.shape[1] != 3 or len(cloud) == 0:
        return {}, {weld_id: "仿真坐标点云为空，无法从点云推断焊接姿态。" for weld_id in weld_lines_by_id}

    for weld_id, line in weld_lines_by_id.items():
        result = analyze_weld_geometry_from_point_cloud(
            cloud,
            np.asarray(line, dtype=np.float64),
            tangent_axis=tangent_axis,
            travel_angle_deg=travel_angle_deg,
        )
        if result.success and result.pose_guide is not None:
            guides[weld_id] = result.pose_guide
            continue
        skipped[weld_id] = result.error or "点云局部几何分析失败。"
    return guides, skipped
