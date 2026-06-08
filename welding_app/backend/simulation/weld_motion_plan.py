from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .weld_path_preview import sample_weld_line
from .weld_pose_parameters import WeldPoseParameters, weld_approach_point_m


@dataclass(frozen=True)
class WeldMotionSegment:
    name: str
    kind: str
    points_m: np.ndarray
    fixed_rotmat: np.ndarray | None = None
    require_pose_ik: bool = False


@dataclass(frozen=True)
class WeldMotionPlan:
    segments: list[WeldMotionSegment]
    sampled_weld_m: np.ndarray
    error: str = ""


def build_weld_motion_waypoints(
    line_m: np.ndarray,
    *,
    spacing_m: float = 0.01,
    max_weld_points: int = 36,
    approach_offset_m: float = 0.05,
    tcp_clearance_m: float = 0.0,
    tcp_clearance_direction_m: np.ndarray | None = None,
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

    if tcp_clearance_m > 0.0 and tcp_clearance_direction_m is not None:
        direction = np.asarray(tcp_clearance_direction_m, dtype=np.float64)
        norm = float(np.linalg.norm(direction))
        if norm > 1e-9:
            sampled = sampled + direction / norm * float(tcp_clearance_m)

    lift = np.array([0.0, 0.0, max(float(approach_offset_m), 0.0)], dtype=np.float64)
    start_approach = sampled[0] + lift
    end_retreat = sampled[-1] + lift
    return WeldMotionPlan(
        segments=[
            WeldMotionSegment(
                name="photo_to_weld_start_approach",
                kind="move",
                points_m=np.asarray([start_approach], dtype=np.float64),
            ),
            WeldMotionSegment(
                name="weld",
                kind="weld",
                points_m=sampled,
            ),
            WeldMotionSegment(
                name="weld_end_retreat_to_photo",
                kind="move",
                points_m=np.asarray([end_retreat], dtype=np.float64),
            ),
        ],
        sampled_weld_m=sampled,
    )


def align_approach_retreat_with_weld_pose(
    plan: WeldMotionPlan,
    *,
    reference_rotmat: np.ndarray,
    weld_pose_params: WeldPoseParameters,
    approach_offset_m: float = 0.05,
) -> WeldMotionPlan:
    """Re-anchor approach/retreat along torch axis with weld-aligned orientation."""
    sampled = np.asarray(plan.sampled_weld_m, dtype=np.float64)
    if len(sampled) < 2 or not plan.segments:
        return plan

    start_approach, start_rot = weld_approach_point_m(
        seam_point_m=sampled[0],
        seam_tangent_m=sampled[1] - sampled[0],
        reference_rotmat=reference_rotmat,
        params=weld_pose_params,
        approach_offset_m=approach_offset_m,
    )
    end_approach, end_rot = weld_approach_point_m(
        seam_point_m=sampled[-1],
        seam_tangent_m=sampled[-1] - sampled[-2],
        reference_rotmat=reference_rotmat,
        params=weld_pose_params,
        approach_offset_m=approach_offset_m,
    )

    segments: list[WeldMotionSegment] = []
    for segment in plan.segments:
        if segment.name == "photo_to_weld_start_approach":
            segments.append(
                WeldMotionSegment(
                    name=segment.name,
                    kind=segment.kind,
                    points_m=np.asarray([start_approach], dtype=np.float64),
                    fixed_rotmat=start_rot,
                    require_pose_ik=True,
                )
            )
            continue
        if segment.name == "weld_end_retreat_to_photo":
            segments.append(
                WeldMotionSegment(
                    name=segment.name,
                    kind=segment.kind,
                    points_m=np.asarray([end_approach], dtype=np.float64),
                    fixed_rotmat=end_rot,
                    require_pose_ik=True,
                )
            )
            continue
        segments.append(segment)
    return WeldMotionPlan(
        segments=segments,
        sampled_weld_m=plan.sampled_weld_m,
        error=plan.error,
    )
