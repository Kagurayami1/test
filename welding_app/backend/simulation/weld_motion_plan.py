from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .weld_path_preview import sample_weld_line


@dataclass(frozen=True)
class WeldMotionSegment:
    name: str
    kind: str
    points_m: np.ndarray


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
