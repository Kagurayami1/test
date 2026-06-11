from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_motion_plan import (
    align_approach_retreat_with_weld_pose,
    build_weld_motion_waypoints,
    segment_allows_position_fallback,
    segment_tangent_at,
    segment_verification_index,
)
from welding_app.backend.simulation.weld_path_runtime import WeldPathRuntimeConfig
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
    assert len(plan.segments[0].points_m) == 2
    assert len(plan.segments[2].points_m) == 2
    np.testing.assert_allclose(plan.segments[0].points_m[-1], [0.10, -0.20, 0.08])
    np.testing.assert_allclose(plan.segments[0].points_m[0], [0.05, -0.20, 0.08])
    np.testing.assert_allclose(plan.segments[1].points_m[0], line[0])
    np.testing.assert_allclose(plan.segments[1].points_m[-1], line[-1])
    np.testing.assert_allclose(plan.segments[2].points_m[0], [0.13, -0.20, 0.08])
    np.testing.assert_allclose(plan.segments[2].points_m[-1], [0.18, -0.20, 0.08])


def test_segment_verification_index_uses_weld_side_of_move_segments() -> None:
    plan = build_weld_motion_waypoints(
        np.array([[0.10, -0.20, 0.03], [0.13, -0.20, 0.03]], dtype=np.float64),
        spacing_m=0.01,
        approach_offset_m=0.05,
    )

    assert segment_verification_index(plan.segments[0]) == -1
    assert segment_verification_index(plan.segments[-1]) == 0


def test_fixed_pose_move_segments_do_not_allow_position_only_fallback() -> None:
    plan = build_weld_motion_waypoints(
        np.array([[0.10, -0.20, 0.03], [0.13, -0.20, 0.03]], dtype=np.float64),
        spacing_m=0.01,
        approach_offset_m=0.05,
    )
    fixed_move = type(plan.segments[0])(
        name=plan.segments[0].name,
        kind=plan.segments[0].kind,
        points_m=plan.segments[0].points_m,
        fixed_rotmat=np.eye(3),
    )

    assert segment_allows_position_fallback(plan.segments[0])
    assert not segment_allows_position_fallback(fixed_move)
    assert not segment_allows_position_fallback(plan.segments[1])


def test_runtime_weld_path_defaults_are_dense_enough_for_collision_planning() -> None:
    config = WeldPathRuntimeConfig()

    assert config.weld_spacing_m <= 0.003
    assert config.max_weld_points >= 120


def test_runtime_weld_path_default_tcp_clearance_is_safe_for_preview() -> None:
    config = WeldPathRuntimeConfig()

    assert config.tcp_clearance_m == 0.010


def test_runtime_weld_path_exposes_search_offsets() -> None:
    config = WeldPathRuntimeConfig()

    assert 0.0 in config.tcp_clearance_extra_offsets_m
    assert max(config.tcp_clearance_extra_offsets_m) >= 0.020
    assert 0.0 in config.approach_retreat_extra_offsets_m
    assert max(config.approach_retreat_extra_offsets_m) >= 0.080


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
    assert len(start_segment.points_m) == 2
    assert len(end_segment.points_m) == 2
    assert not np.allclose(start_segment.points_m[-1], [0.10, -0.20, 0.08])
    offset = start_segment.points_m[-1] - line[0]
    assert np.linalg.norm(offset) > 0.05
    standoff = start_segment.fixed_rotmat[:, 2]
    assert float(np.dot(offset, standoff)) > 0.0
