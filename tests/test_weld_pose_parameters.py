from __future__ import annotations

import json

import numpy as np

from welding_app.backend.simulation.weld_pose_parameters import (
    WeldPoseParameters,
    compute_weld_target_rotmat,
    load_weld_pose_parameters,
    standoff_direction_from_reference,
    target_with_tcp_clearance,
    weld_approach_point_m,
)


def test_default_weld_pose_aligns_tool_x_with_seam_and_tool_z_with_reference() -> None:
    rot = compute_weld_target_rotmat(
        seam_tangent_m=np.array([2.0, 0.0, 0.0]),
        reference_rotmat=np.eye(3),
        params=WeldPoseParameters(),
    )

    np.testing.assert_allclose(rot[:, 0], [1.0, 0.0, 0.0], atol=1e-9)
    np.testing.assert_allclose(rot[:, 2], [0.0, 0.0, 1.0], atol=1e-9)


def test_travel_angle_tilts_torch_axis_toward_seam_direction() -> None:
    rot = compute_weld_target_rotmat(
        seam_tangent_m=np.array([1.0, 0.0, 0.0]),
        reference_rotmat=np.eye(3),
        params=WeldPoseParameters(travel_angle_deg=30.0),
    )

    assert rot[0, 2] > 0.45
    assert rot[2, 2] > 0.85


def test_target_with_tcp_clearance_offsets_along_photo_standoff() -> None:
    reference = np.eye(3)
    target = target_with_tcp_clearance(
        point_m=np.array([0.1, 0.2, 0.3]),
        target_rotmat=reference,
        params=WeldPoseParameters(tcp_clearance_m=0.002),
        reference_rotmat=reference,
    )

    np.testing.assert_allclose(target, [0.1, 0.2, 0.302], atol=1e-12)


def test_tcp_clearance_retracts_on_photo_pose_side() -> None:
    reference = np.eye(3)
    rot = compute_weld_target_rotmat(
        seam_tangent_m=np.array([1.0, 0.0, 0.0]),
        reference_rotmat=reference,
        params=WeldPoseParameters(),
    )
    target = target_with_tcp_clearance(
        point_m=np.array([0.1, -0.2, 0.03]),
        target_rotmat=rot,
        params=WeldPoseParameters(tcp_clearance_m=0.002),
        reference_rotmat=reference,
    )

    assert target[2] > 0.03


def test_standoff_direction_flips_when_weld_axis_opposes_photo_pose() -> None:
    reference = np.eye(3)
    weld_rot = np.diag([1.0, 1.0, -1.0])

    standoff = standoff_direction_from_reference(weld_rot, reference, WeldPoseParameters())

    np.testing.assert_allclose(standoff, [0.0, 0.0, 1.0], atol=1e-9)


def test_weld_approach_point_is_further_than_clearance_on_photo_side() -> None:
    reference = np.eye(3)
    seam = np.array([0.1, -0.2, 0.03])
    params = WeldPoseParameters(tcp_clearance_m=0.002)
    approach, rot = weld_approach_point_m(
        seam_point_m=seam,
        seam_tangent_m=np.array([0.03, 0.0, 0.0]),
        reference_rotmat=reference,
        params=params,
        approach_offset_m=0.05,
    )
    clearance = target_with_tcp_clearance(
        point_m=seam,
        target_rotmat=rot,
        params=params,
        reference_rotmat=reference,
    )

    np.testing.assert_allclose(approach, [0.1, -0.2, 0.03 + 0.002 + 0.05], atol=1e-12)
    assert approach[2] > clearance[2] > seam[2]
    np.testing.assert_allclose(rot[:, 2], [0.0, 0.0, 1.0], atol=1e-9)


def test_load_weld_pose_parameters_from_json(tmp_path) -> None:
    path = tmp_path / "weld_pose.json"
    path.write_text(
        json.dumps(
            {
                "tcp_clearance_mm": 3.5,
                "seam_direction_sign": -1,
                "torch_roll_deg": 5.0,
                "travel_angle_deg": 10.0,
                "work_angle_deg": -12.0,
                "torch_axis_local": [0.0, 0.0, -1.0],
            }
        ),
        encoding="utf-8",
    )

    params = load_weld_pose_parameters(path)

    assert params.tcp_clearance_m == 0.0035
    assert params.seam_direction_sign == -1
    assert params.torch_roll_deg == 5.0
    assert params.travel_angle_deg == 10.0
    assert params.work_angle_deg == -12.0
    np.testing.assert_allclose(params.torch_axis_local, [0.0, 0.0, -1.0])
