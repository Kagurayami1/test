from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_motion_plan import (
    align_approach_retreat_with_weld_pose,
    build_weld_motion_waypoints,
)
from welding_app.backend.simulation.weld_pose_parameters import WeldPoseParameters


def test_build_weld_motion_waypoints_wraps_weld_with_approach_and_retreat() -> None:
    line = np.array(
        [
            [0.10, -0.20, 0.03],
            [0.13, -0.20, 0.03],
        ],
        dtype=np.float64,
    )

    plan = build_weld_motion_waypoints(line, spacing_m=0.01, approach_offset_m=0.05)

    assert [segment.kind for segment in plan.segments] == ["move", "weld", "move"]
    np.testing.assert_allclose(plan.segments[0].points_m[-1], [0.10, -0.20, 0.08])
    np.testing.assert_allclose(plan.segments[1].points_m[0], line[0])
    np.testing.assert_allclose(plan.segments[1].points_m[-1], line[-1])
    np.testing.assert_allclose(plan.segments[2].points_m[0], [0.13, -0.20, 0.08])


def test_build_weld_motion_waypoints_applies_tcp_clearance_along_tool_direction() -> None:
    line = np.array(
        [
            [0.10, -0.20, 0.03],
            [0.13, -0.20, 0.03],
        ],
        dtype=np.float64,
    )

    plan = build_weld_motion_waypoints(
        line,
        spacing_m=0.03,
        approach_offset_m=0.05,
        tcp_clearance_m=0.002,
        tcp_clearance_direction_m=np.array([0.0, -2.0, 0.0], dtype=np.float64),
    )

    np.testing.assert_allclose(plan.sampled_weld_m[0], [0.10, -0.202, 0.03])
    np.testing.assert_allclose(plan.sampled_weld_m[-1], [0.13, -0.202, 0.03])
    np.testing.assert_allclose(plan.segments[0].points_m[-1], [0.10, -0.202, 0.08])


def test_align_approach_retreat_with_weld_pose_uses_torch_axis_offset() -> None:
    line = np.array(
        [
            [0.10, -0.20, 0.03],
            [0.13, -0.20, 0.03],
        ],
        dtype=np.float64,
    )
    plan = build_weld_motion_waypoints(line, spacing_m=0.03, approach_offset_m=0.05)
    aligned = align_approach_retreat_with_weld_pose(
        plan,
        reference_rotmat=np.eye(3),
        weld_pose_params=WeldPoseParameters(tcp_clearance_m=0.002),
        approach_offset_m=0.05,
    )

    approach = aligned.segments[0]
    retreat = aligned.segments[-1]
    assert approach.require_pose_ik
    assert retreat.require_pose_ik
    assert approach.fixed_rotmat is not None
    assert retreat.fixed_rotmat is not None
    seam_start = line[0]
    seam_end = line[-1]
    start_standoff = approach.points_m[0] - seam_start
    end_standoff = retreat.points_m[0] - seam_end
    assert float(np.linalg.norm(start_standoff)) > 0.05
    assert float(np.linalg.norm(end_standoff)) > 0.05


def test_build_weld_motion_waypoints_rejects_invalid_weld_line() -> None:
    plan = build_weld_motion_waypoints(np.array([[0.0, 0.0, 0.0]]))

    assert plan.segments == []
    assert "焊缝点位不足" in plan.error
