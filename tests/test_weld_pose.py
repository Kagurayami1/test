from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_pose import (
    WeldPoseGuide,
    compute_fillet_weld_rotmat,
    infer_pose_bisector_axis,
    iter_adaptive_weld_rotmat_candidates,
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
    np.testing.assert_allclose(rot[:, 0], [1.0, 0.0, 0.0], atol=1e-9)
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
    assert tilted[0, 2] > base[0, 2]
    np.testing.assert_allclose(np.linalg.norm(tilted[:, 2]), 1.0, atol=1e-9)


def test_adaptive_weld_rotmat_candidates_include_nominal_and_fallbacks() -> None:
    guide = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=45.0,
    )
    reference = np.eye(3, dtype=np.float64)

    candidates = list(
        iter_adaptive_weld_rotmat_candidates(
            seam_tangent_m=np.array([1.0, 0.0, 0.0], dtype=np.float64),
            pose_guide=guide,
            reference_rotmat=reference,
        )
    )

    assert len(candidates) >= 4
    assert any(np.allclose(candidate, reference, atol=1e-9) for candidate in candidates)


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
    reference = np.eye(3, dtype=np.float64)
    target = np.diag([1.0, -1.0, -1.0])
    seam = np.array([0.1, -0.2, 0.03], dtype=np.float64)

    offset = weld_tcp_target_position_m(seam, target, reference, 0.002)
    delta = offset - seam

    assert np.linalg.norm(delta) > 0.001
    np.testing.assert_allclose(delta / np.linalg.norm(delta), [0.0, 0.0, 1.0], atol=1e-9)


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
