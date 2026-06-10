from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_motion_plan import (
    align_approach_retreat_with_weld_pose,
    build_weld_motion_waypoints,
    segment_tangent_at,
)
from welding_app.backend.simulation.weld_pose import WeldPoseGuide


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


def test_build_weld_motion_waypoints_rejects_invalid_weld_line() -> None:
    plan = build_weld_motion_waypoints(np.array([[0.0, 0.0, 0.0]]))

    assert plan.segments == []
    assert "焊缝点位不足" in plan.error


def test_segment_tangent_at_handles_endpoints_and_middle_points() -> None:
    points = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [1.0, 1.0, 0.0],
        ],
        dtype=np.float64,
    )

    np.testing.assert_allclose(segment_tangent_at(points, 0), [1.0, 0.0, 0.0])
    np.testing.assert_allclose(segment_tangent_at(points, 1), [1.0, 1.0, 0.0])
    np.testing.assert_allclose(segment_tangent_at(points, 2), [0.0, 1.0, 0.0])
    assert segment_tangent_at(np.array([[0.0, 0.0, 0.0]]), 0) is None


def test_align_approach_retreat_offsets_along_weld_torch_axis() -> None:
    line = np.array(
        [
            [0.10, -0.20, 0.03],
            [0.10, -0.20, 0.07],
        ],
        dtype=np.float64,
    )
    plan = build_weld_motion_waypoints(line, spacing_m=0.01, approach_offset_m=0.05)
    pose_guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=0.0,
    )
    reference_rot = np.diag([1.0, -1.0, -1.0])

    aligned, error = align_approach_retreat_with_weld_pose(
        plan,
        pose_guide=pose_guide,
        reference_rotmat=reference_rot,
        approach_offset_m=0.05,
        tcp_clearance_m=0.002,
    )

    assert error == ""
    start_segment = aligned.segments[0]
    end_segment = aligned.segments[-1]
    assert start_segment.fixed_rotmat is not None
    assert end_segment.fixed_rotmat is not None
    assert not np.allclose(start_segment.points_m[0], [0.10, -0.20, 0.08])
    offset = start_segment.points_m[0] - line[0]
    assert np.linalg.norm(offset) > 0.05
    standoff = start_segment.fixed_rotmat[:, 2]
    if float(np.dot(standoff, reference_rot[:, 2])) < 0.0:
        standoff = -standoff
    assert float(np.dot(offset, standoff)) > 0.0
