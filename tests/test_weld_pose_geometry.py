from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_pose_geometry import (
    FilletPoseParameters,
    build_fillet_frame,
    classify_weld_seam,
    compute_reference_welding_pose_frame,
)


def test_classify_weld_seam_matches_reference_horizontal_threshold() -> None:
    assert classify_weld_seam(np.array([1.0, 0.0, 0.1])) == "horizontal"
    assert classify_weld_seam(np.array([0.1, 0.0, 1.0])) == "vertical"


def test_build_fillet_frame_uses_tangent_and_approach_axis() -> None:
    rot = build_fillet_frame(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        approach_axis_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        params=FilletPoseParameters(tangent_axis="x"),
    )

    assert rot is not None
    np.testing.assert_allclose(rot[:, 2], [0.0, 0.0, 1.0], atol=1e-9)
    np.testing.assert_allclose(rot.T @ rot, np.eye(3), atol=1e-9)


def test_build_fillet_frame_applies_travel_angle_toward_seam_direction() -> None:
    base = build_fillet_frame(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        approach_axis_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        params=FilletPoseParameters(tangent_axis="x", travel_angle_deg=0.0),
    )
    tilted = build_fillet_frame(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        approach_axis_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        params=FilletPoseParameters(tangent_axis="x", travel_angle_deg=15.0),
    )

    assert base is not None
    assert tilted is not None
    assert not np.allclose(tilted, base)
    np.testing.assert_allclose(tilted.T @ tilted, np.eye(3), atol=1e-9)


def test_build_fillet_frame_applies_work_angle_around_tangent() -> None:
    tilted = build_fillet_frame(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        approach_axis_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        params=FilletPoseParameters(tangent_axis="x", work_angle_deg=10.0),
    )

    assert tilted is not None
    assert not np.allclose(tilted[:, 2], [0.0, 0.0, 1.0])
    np.testing.assert_allclose(np.linalg.norm(tilted[:, 2]), 1.0, atol=1e-9)


def test_reference_welding_pose_frame_matches_motion_planning_core_for_horizontal_seam() -> None:
    rot = compute_reference_welding_pose_frame(
        torch_axis_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        start_point_m=np.array([0.0, 0.0, 0.0], dtype=np.float64),
        end_point_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
    )

    assert rot is not None
    np.testing.assert_allclose(rot.T @ rot, np.eye(3), atol=1e-9)
    np.testing.assert_allclose(rot @ np.array([0.0, 0.0, -1.0]), [0.0, 0.0, 1.0], atol=1e-9)


def test_reference_welding_pose_frame_changes_z_rotation_for_vertical_seam() -> None:
    horizontal = compute_reference_welding_pose_frame(
        torch_axis_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        start_point_m=np.array([0.0, 0.0, 0.0], dtype=np.float64),
        end_point_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
    )
    vertical = compute_reference_welding_pose_frame(
        torch_axis_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        start_point_m=np.array([0.0, 0.0, 0.0], dtype=np.float64),
        end_point_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
    )

    assert horizontal is not None
    assert vertical is not None
    assert not np.allclose(horizontal, vertical)
