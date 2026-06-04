from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.workpiece_weld_overlay import (
    outward_visibility_offset_m,
    transform_weld_points_to_sim,
)


def test_transform_weld_points_to_sim_uses_meters_and_body_pose() -> None:
    body_transform_m = np.eye(4, dtype=float)
    body_transform_m[:3, 3] = [1.0, 2.0, 3.0]
    points_mm = np.array([[0.0, 0.0, 0.0], [100.0, 0.0, 50.0]])

    transformed = transform_weld_points_to_sim(points_mm, body_transform_m)

    np.testing.assert_allclose(transformed, [[1.0, 2.0, 3.0], [1.1, 2.0, 3.05]])


def test_transform_weld_points_to_sim_matches_mujoco_mesh_scale_signs() -> None:
    body_transform_m = np.eye(4, dtype=float)
    points_mm = np.array([[100.0, 20.0, 30.0], [0.0, 0.0, 0.0]])

    transformed = transform_weld_points_to_sim(
        points_mm,
        body_transform_m,
        mesh_scale_signs=(-1.0, 1.0, -1.0),
    )

    np.testing.assert_allclose(transformed, [[-0.1, 0.02, -0.03], [0.0, 0.0, 0.0]])


def test_transform_weld_points_to_sim_removes_stl_alignment_offset() -> None:
    body_transform_m = np.eye(4, dtype=float)
    points_mm = np.array([[110.0, 20.0, 30.0], [210.0, 20.0, 30.0]])

    transformed = transform_weld_points_to_sim(
        points_mm,
        body_transform_m,
        stl_alignment_offset_mm=np.array([100.0, 20.0, 30.0]),
    )

    np.testing.assert_allclose(transformed, [[0.01, 0.0, 0.0], [0.11, 0.0, 0.0]])


def test_outward_visibility_offset_follows_line_side_of_mesh_center() -> None:
    top = np.array([[10.0, 0.0, 20.0], [20.0, 0.0, 20.0]])
    bottom = np.array([[10.0, 0.0, -20.0], [20.0, 0.0, -20.0]])
    center = np.array([0.0, 0.0, 0.0])

    top_offset = outward_visibility_offset_m(top, center)
    bottom_offset = outward_visibility_offset_m(bottom, center)

    assert top_offset[2] > 0.0
    assert bottom_offset[2] < 0.0
    np.testing.assert_allclose(np.linalg.norm(top_offset), 0.001)
    np.testing.assert_allclose(np.linalg.norm(bottom_offset), 0.001)
