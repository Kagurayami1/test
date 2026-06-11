from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .weld_path_preview import sample_weld_line
from .weld_pose import (
    WeldPoseGuide,
    weld_approach_retreat_pose_at_seam_point,
    weld_endpoint_pose_at_rotmat,
)


@dataclass(frozen=True)
class WeldMotionSegment:
    name: str
    kind: str
    points_m: np.ndarray
    fixed_rotmat: np.ndarray | None = None


@dataclass(frozen=True)
class WeldMotionPlan:
    segments: list[WeldMotionSegment]
    sampled_weld_m: np.ndarray
    error: str = ""


def segment_verification_index(segment: WeldMotionSegment) -> int:
    """Return the segment point index that should be used for endpoint IK error."""
    if segment.name == "photo_to_weld_start_approach":
        return -1
    if segment.name == "weld_end_retreat_to_photo":
        return 0
    return -1


def segment_allows_position_fallback(segment: WeldMotionSegment) -> bool:
    """Position-only IK is only acceptable for unconstrained non-weld moves."""
    return segment.kind != "weld" and segment.fixed_rotmat is None


def segment_tangent_at(points_m: np.ndarray, index: int) -> np.ndarray | None:
    """Return a stable local tangent for a polyline point."""
    points = np.asarray(points_m, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2:
        return None
    idx = int(np.clip(index, 0, len(points) - 1))
    if idx <= 0:
        forward = points[1] - points[0]
        return forward
    if idx >= len(points) - 1:
        backward = points[-1] - points[-2]
        return backward
    forward = points[idx + 1] - points[idx]
    backward = points[idx] - points[idx - 1]
    blended = forward + backward
    if float(np.linalg.norm(blended)) > 1e-12:
        return blended
    return forward


def weld_safe_transition_point(
    seam_point_m: np.ndarray,
    seam_tangent_m: np.ndarray,
    *,
    direction_sign: float,
    approach_offset_m: float,
) -> np.ndarray:
    """Return a coarse safe transition point outside the seam endpoint."""
    point = np.asarray(seam_point_m, dtype=np.float64)
    tangent = np.asarray(seam_tangent_m, dtype=np.float64)
    norm = float(np.linalg.norm(tangent))
    if norm <= 1e-12:
        tangent_unit = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    else:
        tangent_unit = tangent / norm
    offset = max(float(approach_offset_m), 0.0)
    lift = np.array([0.0, 0.0, offset], dtype=np.float64)
    return point + lift + tangent_unit * float(direction_sign) * offset


def build_weld_motion_waypoints(
    line_m: np.ndarray,
    *,
    spacing_m: float = 0.01,
    max_weld_points: int = 36,
    approach_offset_m: float = 0.05,
) -> WeldMotionPlan:
    """Build the first-version photo/approach/weld/retreat waypoint skeleton."""
    sampled = sample_weld_line(
        line_m,
        spacing_m=spacing_m,
        max_points=max_weld_points,
    )
    if len(sampled) < 2:
        return WeldMotionPlan(
            segments=[],
            sampled_weld_m=np.empty((0, 3), dtype=np.float64),
            error="焊缝点位不足，无法生成完整运动路径",
        )

    lift = np.array([0.0, 0.0, max(float(approach_offset_m), 0.0)], dtype=np.float64)
    start_approach = sampled[0] + lift
    end_retreat = sampled[-1] + lift
    start_tangent = sampled[1] - sampled[0]
    end_tangent = sampled[-1] - sampled[-2]
    start_safe = weld_safe_transition_point(
        sampled[0],
        start_tangent,
        direction_sign=-1.0,
        approach_offset_m=approach_offset_m,
    )
    end_safe = weld_safe_transition_point(
        sampled[-1],
        end_tangent,
        direction_sign=1.0,
        approach_offset_m=approach_offset_m,
    )
    return WeldMotionPlan(
        segments=[
            WeldMotionSegment(
                name="photo_to_weld_start_approach",
                kind="move",
                points_m=np.asarray([start_safe, start_approach], dtype=np.float64),
            ),
            WeldMotionSegment(
                name="weld",
                kind="weld",
                points_m=sampled,
            ),
            WeldMotionSegment(
                name="weld_end_retreat_to_photo",
                kind="move",
                points_m=np.asarray([end_retreat, end_safe], dtype=np.float64),
            ),
        ],
        sampled_weld_m=sampled,
    )


def align_approach_retreat_with_weld_pose(
    plan: WeldMotionPlan,
    *,
    pose_guide: WeldPoseGuide,
    reference_rotmat: np.ndarray,
    approach_offset_m: float = 0.05,
    tcp_clearance_m: float = 0.0,
) -> tuple[WeldMotionPlan, str]:
    """Re-anchor approach/retreat along the weld torch axis instead of world +Z."""
    sampled = np.asarray(plan.sampled_weld_m, dtype=np.float64)
    if len(sampled) < 2 or not plan.segments:
        return plan, ""

    start_tangent = sampled[1] - sampled[0]
    end_tangent = sampled[-1] - sampled[-2]
    start_pose = weld_approach_retreat_pose_at_seam_point(
        seam_point_m=sampled[0],
        seam_tangent_m=start_tangent,
        pose_guide=pose_guide,
        reference_rotmat=reference_rotmat,
        approach_offset_m=approach_offset_m,
        tcp_clearance_m=tcp_clearance_m,
    )
    end_pose = weld_approach_retreat_pose_at_seam_point(
        seam_point_m=sampled[-1],
        seam_tangent_m=end_tangent,
        pose_guide=pose_guide,
        reference_rotmat=reference_rotmat,
        approach_offset_m=approach_offset_m,
        tcp_clearance_m=tcp_clearance_m,
    )
    if start_pose is None or end_pose is None:
        return plan, "接近/退离点无法按焊接姿态生成，请检查焊缝法向数据"

    start_approach, start_rot = start_pose
    end_retreat, end_rot = end_pose
    segments: list[WeldMotionSegment] = []
    for segment in plan.segments:
        if segment.name == "photo_to_weld_start_approach":
            safe_points = np.asarray(segment.points_m[:-1], dtype=np.float64)
            points = np.vstack([safe_points, start_approach]) if len(safe_points) else np.asarray([start_approach])
            segments.append(
                WeldMotionSegment(
                    name=segment.name,
                    kind=segment.kind,
                    points_m=np.asarray(points, dtype=np.float64),
                    fixed_rotmat=start_rot,
                )
            )
            continue
        if segment.name == "weld_end_retreat_to_photo":
            safe_points = np.asarray(segment.points_m[1:], dtype=np.float64)
            points = np.vstack([end_retreat, safe_points]) if len(safe_points) else np.asarray([end_retreat])
            segments.append(
                WeldMotionSegment(
                    name=segment.name,
                    kind=segment.kind,
                    points_m=np.asarray(points, dtype=np.float64),
                    fixed_rotmat=end_rot,
                )
            )
            continue
        segments.append(segment)
    return (
        WeldMotionPlan(
            segments=segments,
            sampled_weld_m=plan.sampled_weld_m,
            error=plan.error,
        ),
        "",
    )


def apply_weld_endpoint_poses_to_plan(
    plan: WeldMotionPlan,
    *,
    start_rotmat: np.ndarray,
    end_rotmat: np.ndarray,
    reference_rotmat: np.ndarray,
    approach_offset_m: float = 0.05,
    tcp_clearance_m: float = 0.0,
) -> WeldMotionPlan:
    """Align approach/retreat segments with adaptive weld endpoint orientations."""
    sampled = np.asarray(plan.sampled_weld_m, dtype=np.float64)
    if len(sampled) < 1 or not plan.segments:
        return plan

    start_point, start_rot = weld_endpoint_pose_at_rotmat(
        seam_point_m=sampled[0],
        weld_rotmat=start_rotmat,
        reference_rotmat=reference_rotmat,
        approach_offset_m=approach_offset_m,
        tcp_clearance_m=tcp_clearance_m,
    )
    end_point, end_rot = weld_endpoint_pose_at_rotmat(
        seam_point_m=sampled[-1],
        weld_rotmat=end_rotmat,
        reference_rotmat=reference_rotmat,
        approach_offset_m=approach_offset_m,
        tcp_clearance_m=tcp_clearance_m,
    )
    segments: list[WeldMotionSegment] = []
    for segment in plan.segments:
        if segment.name == "photo_to_weld_start_approach":
            safe_points = np.asarray(segment.points_m[:-1], dtype=np.float64)
            points = np.vstack([safe_points, start_point]) if len(safe_points) else np.asarray([start_point])
            segments.append(
                WeldMotionSegment(
                    name=segment.name,
                    kind=segment.kind,
                    points_m=np.asarray(points, dtype=np.float64),
                    fixed_rotmat=start_rot,
                )
            )
            continue
        if segment.name == "weld_end_retreat_to_photo":
            safe_points = np.asarray(segment.points_m[1:], dtype=np.float64)
            points = np.vstack([end_point, safe_points]) if len(safe_points) else np.asarray([end_point])
            segments.append(
                WeldMotionSegment(
                    name=segment.name,
                    kind=segment.kind,
                    points_m=np.asarray(points, dtype=np.float64),
                    fixed_rotmat=end_rot,
                )
            )
            continue
        segments.append(segment)
    return WeldMotionPlan(
        segments=segments,
        sampled_weld_m=plan.sampled_weld_m,
        error=plan.error,
    )
