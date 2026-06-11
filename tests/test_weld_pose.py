from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_pose import (
    WeldPoseGuide,
    compute_fillet_weld_rotmat,
    infer_pose_bisector_axis,
    iter_adaptive_weld_rotmat_candidates,
    iter_standoff_target_positions,
    nominal_fillet_weld_rotmat,
    rotmat_geodesic_degrees,
    weld_standoff_direction,
    weld_approach_retreat_pose_at_seam_point,
    weld_pose_guide_is_usable,
    weld_pose_guide_unusable_reason,
    weld_tcp_target_position_m,
)


def test_fillet_pose_uses_bisector_as_tool_z_and_x_as_tangent() -> None:
    rot = compute_fillet_weld_rotmat(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        pose_guide=WeldPoseGuide(
            tangent_axis="x",
            normal_a_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
            normal_b_m=np.array([0.0, 1.0, 0.0], dtype=np.float64),
        ),
    )

    assert rot is not None
    expected_z = np.array([0.0, 1.0, 1.0], dtype=np.float64) / np.sqrt(2.0)
    np.testing.assert_allclose(rot[:, 2], expected_z, atol=1e-9)
    np.testing.assert_allclose(rot.T @ rot, np.eye(3), atol=1e-9)


def test_fillet_pose_can_use_y_as_tangent_axis() -> None:
    rot = compute_fillet_weld_rotmat(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        pose_guide=WeldPoseGuide(
            tangent_axis="y",
            normal_a_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
            normal_b_m=np.array([0.0, 1.0, 0.0], dtype=np.float64),
        ),
    )

    assert rot is not None
    np.testing.assert_allclose(rot[:, 1], [1.0, 0.0, 0.0], atol=1e-9)
    np.testing.assert_allclose(rot.T @ rot, np.eye(3), atol=1e-9)


def test_fillet_pose_travel_angle_tilts_tool_z_toward_tangent() -> None:
    base = compute_fillet_weld_rotmat(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        pose_guide=WeldPoseGuide(
            tangent_axis="x",
            bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
            travel_angle_deg=0.0,
        ),
    )
    tilted = compute_fillet_weld_rotmat(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        pose_guide=WeldPoseGuide(
            tangent_axis="x",
            bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
            travel_angle_deg=15.0,
        ),
    )

    assert base is not None
    assert tilted is not None
    assert not np.allclose(tilted, base)
    np.testing.assert_allclose(np.linalg.norm(tilted[:, 2]), 1.0, atol=1e-9)


def test_adaptive_weld_rotmat_candidates_include_nominal_and_fallbacks() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=45.0,
    )
    tangent = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    nominal = nominal_fillet_weld_rotmat(seam_tangent_m=tangent, pose_guide=guide)

    candidates = list(
        iter_adaptive_weld_rotmat_candidates(
            seam_tangent_m=tangent,
            pose_guide=guide,
        )
    )

    assert nominal is not None
    assert len(candidates) >= 4
    assert any(np.allclose(candidate, nominal, atol=1e-9) for candidate in candidates)


def test_adaptive_weld_rotmat_candidates_do_not_blindly_roll_tool_by_default() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=0.0,
    )
    reference = np.eye(3, dtype=np.float64)

    candidates = list(
        iter_adaptive_weld_rotmat_candidates(
            seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
            pose_guide=guide,
            reference_rotmat=reference,
        )
    )

    assert candidates
    assert not any(np.allclose(candidate[:, 0], [0.0, 1.0, 0.0], atol=1e-9) for candidate in candidates)
    assert any(np.allclose(candidate[:, 0], [1.0, 0.0, 0.0], atol=1e-9) for candidate in candidates)


def test_adaptive_weld_rotmat_candidates_include_tangent_axis_tilts() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=0.0,
    )

    candidates = list(
        iter_adaptive_weld_rotmat_candidates(
            seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
            pose_guide=guide,
            reference_rotmat=np.eye(3, dtype=np.float64),
            tangent_tilt_degrees=(30.0, -30.0),
            tool_roll_degrees=(),
        )
    )

    assert any(not np.allclose(candidate, candidates[0]) for candidate in candidates[1:])


def test_infer_pose_bisector_axis_for_opposing_face_normals() -> None:
    inferred = infer_pose_bisector_axis(
        np.array([0.0, 0.0, -1.0], dtype=np.float64),
        np.array([0.0, 0.0, 1.0], dtype=np.float64),
        np.array([0.0, -1.0, 0.0], dtype=np.float64),
    )

    assert inferred is not None
    expected = np.array([1.0, 0.0, 1.0], dtype=np.float64) / np.sqrt(2.0)
    assert abs(float(np.dot(inferred, expected))) > 0.99
    np.testing.assert_allclose(np.linalg.norm(inferred), 1.0, atol=1e-9)


def test_opposing_face_normals_make_pose_guide_unusable() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        normal_a_m=np.array([0.0, 0.0, -1.0], dtype=np.float64),
        normal_b_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
    )

    assert not weld_pose_guide_is_usable(guide)
    assert "两面法向相反或退化" in weld_pose_guide_unusable_reason(guide)
    assert compute_fillet_weld_rotmat(
        seam_tangent_m=np.array([0.0, -1.0, 0.0], dtype=np.float64),
        pose_guide=guide,
    ) is None


def test_weld_tcp_target_position_offsets_along_torch_standoff() -> None:
    target = np.diag([1.0, -1.0, -1.0])
    seam = np.array([0.1, -0.2, 0.03], dtype=np.float64)

    offset = weld_tcp_target_position_m(seam, target, tcp_clearance_m=0.002)
    delta = offset - seam

    assert np.linalg.norm(delta) > 0.001
    np.testing.assert_allclose(delta / np.linalg.norm(delta), [0.0, 0.0, -1.0], atol=1e-9)


def test_iter_standoff_target_positions_moves_farther_from_seam() -> None:
    reference = np.eye(3, dtype=np.float64)
    target = np.eye(3, dtype=np.float64)
    base = np.array([0.1, -0.2, 0.03], dtype=np.float64)

    positions = list(
        iter_standoff_target_positions(
            base,
            target,
            reference,
            extra_offsets_m=(0.0, 0.02, 0.04),
        )
    )

    assert len(positions) == 3
    np.testing.assert_allclose(positions[0], base)
    np.testing.assert_allclose(positions[1], base + [0.0, 0.0, 0.02])
    np.testing.assert_allclose(positions[2], base + [0.0, 0.0, 0.04])


def test_fillet_pose_roll_follows_reference_rotmat() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        normal_a_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        normal_b_m=np.array([0.0, 1.0, 0.0], dtype=np.float64),
        travel_angle_deg=15.0,
    )
    tangent = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    photo_a = np.eye(3, dtype=np.float64)
    photo_b = np.diag([-1.0, -1.0, -1.0])

    rot_a = compute_fillet_weld_rotmat(
        seam_tangent_m=tangent,
        pose_guide=guide,
        reference_rotmat=photo_a,
    )
    rot_b = compute_fillet_weld_rotmat(
        seam_tangent_m=tangent,
        pose_guide=guide,
        reference_rotmat=photo_b,
    )

    assert rot_a is not None
    assert rot_b is not None
    assert float(np.dot(rot_a[:, 0], photo_a[:, 0])) > 0.99
    assert float(np.dot(rot_b[:, 0], photo_b[:, 0])) > 0.99


def test_fillet_pose_roll_aligns_to_reference_tool_frame_when_available() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=0.0,
    )
    rot = compute_fillet_weld_rotmat(
        seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
        pose_guide=guide,
        reference_rotmat=np.eye(3, dtype=np.float64),
    )

    assert rot is not None
    np.testing.assert_allclose(rot[:, 2], [0.0, 0.0, 1.0], atol=1e-9)
    assert float(np.dot(rot[:, 0], [1.0, 0.0, 0.0])) > 0.99


def test_adaptive_candidates_prefer_continuity_from_previous_pose() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=0.0,
    )
    tangent = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    previous = np.array(
        [
            [0.0, 1.0, 0.0],
            [-1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )

    candidates = list(
        iter_adaptive_weld_rotmat_candidates(
            seam_tangent_m=tangent,
            pose_guide=guide,
            previous_rotmat=previous,
            tangent_tilt_degrees=(),
            tool_roll_degrees=(),
        )
    )

    assert candidates
    assert rotmat_geodesic_degrees(previous, candidates[0]) <= rotmat_geodesic_degrees(
        previous,
        candidates[-1],
    )


def test_adaptive_candidates_can_flip_standoff_toward_preferred_side() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, -1.0], dtype=np.float64),
        travel_angle_deg=0.0,
    )

    candidates = list(
        iter_adaptive_weld_rotmat_candidates(
            seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
            pose_guide=guide,
            preferred_standoff_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
            tangent_tilt_degrees=(),
            tool_roll_degrees=(),
        )
    )

    assert candidates
    first_standoff = weld_standoff_direction(candidates[0])
    assert float(np.dot(first_standoff, [0.0, 0.0, 1.0])) > 0.99


def test_approach_retreat_pose_offsets_along_torch_axis() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=0.0,
    )
    seam_point = np.array([0.1, -0.2, 0.03], dtype=np.float64)
    tangent = np.array([0.0, 0.0, 0.04], dtype=np.float64)
    reference = np.eye(3, dtype=np.float64)

    result = weld_approach_retreat_pose_at_seam_point(
        seam_point_m=seam_point,
        seam_tangent_m=tangent,
        pose_guide=guide,
        reference_rotmat=reference,
        approach_offset_m=0.05,
        tcp_clearance_m=0.002,
    )

    assert result is not None
    point, rot = result
    np.testing.assert_allclose(rot[:, 2], [0.0, 0.0, 1.0], atol=1e-9)
    assert point[2] > seam_point[2]
    np.testing.assert_allclose(point[:2], seam_point[:2], atol=1e-9)
