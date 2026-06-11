from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.workpiece_weld_overlay import (
    outward_visibility_offset_m,
    transform_weld_normal_to_sim,
    transform_weld_points_to_sim,
    weld_lines_by_id_for_pose_result,
    weld_pose_guides_from_point_cloud_by_id,
    weld_pose_guide_catalog_for_pose_result,
    weld_pose_guides_by_id_for_pose_result,
)
from welding_app.io.welds_catalog import WeldSeamDef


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


class _PoseResult:
    stl_path = None
    mesh_scale_signs = (1.0, 1.0, 1.0)


def test_weld_lines_can_be_generated_without_visibility_offset(monkeypatch) -> None:
    monkeypatch.setattr(
        "welding_app.backend.simulation.workpiece_weld_overlay.stl_alignment_offset_mm",
        lambda _path: None,
    )
    monkeypatch.setattr(
        "welding_app.backend.simulation.workpiece_weld_overlay._mesh_center_mm",
        lambda _path: np.array([0.0, 0.0, 0.0]),
    )
    monkeypatch.setattr(
        "welding_app.backend.simulation.workpiece_weld_overlay.workpiece_transform_matrix_in_mujoco",
        lambda _pose_result: np.eye(4, dtype=float),
    )
    seam = WeldSeamDef(
        weld_id="W0001",
        label="W0001",
        points=[[10.0, 0.0, -20.0], [20.0, 0.0, -20.0]],
    )

    display = weld_lines_by_id_for_pose_result(_PoseResult(), [seam])
    raw = weld_lines_by_id_for_pose_result(
        _PoseResult(),
        [seam],
        visibility_offset_distance_m=0.0,
    )

    assert display["W0001"][0, 2] < raw["W0001"][0, 2]
    np.testing.assert_allclose(raw["W0001"], [[0.01, 0.0, -0.02], [0.02, 0.0, -0.02]])


def test_transform_weld_normal_to_sim_uses_rotation_and_mesh_scale_signs() -> None:
    body_transform_m = np.eye(4, dtype=float)
    body_transform_m[:3, :3] = np.array(
        [
            [0.0, -1.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=float,
    )

    transformed = transform_weld_normal_to_sim(
        np.array([1.0, 0.0, 0.0]),
        body_transform_m,
        mesh_scale_signs=(-1.0, 1.0, 1.0),
    )

    np.testing.assert_allclose(transformed, [0.0, -1.0, 0.0])


def test_weld_pose_guides_can_be_generated_from_pose_result(monkeypatch) -> None:
    monkeypatch.setattr(
        "welding_app.backend.simulation.workpiece_weld_overlay.workpiece_transform_matrix_in_mujoco",
        lambda _pose_result: np.eye(4, dtype=float),
    )
    seam = WeldSeamDef(
        weld_id="W0001",
        label="W0001",
        points=[[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]],
        face_normal_a=np.array([0.0, 0.0, 1.0]),
        face_normal_b=np.array([0.0, 1.0, 0.0]),
    )

    guides = weld_pose_guides_by_id_for_pose_result(
        _PoseResult(),
        [seam],
        tangent_axis="y",
        travel_angle_deg=45.0,
    )

    assert guides["W0001"].tangent_axis == "y"
    assert guides["W0001"].travel_angle_deg == 45.0
    np.testing.assert_allclose(guides["W0001"].normal_a_m, [0.0, 0.0, 1.0])


def test_weld_pose_catalog_infers_bisector_for_opposing_face_normals(monkeypatch) -> None:
    monkeypatch.setattr(
        "welding_app.backend.simulation.workpiece_weld_overlay.workpiece_transform_matrix_in_mujoco",
        lambda _pose_result: np.eye(4, dtype=float),
    )
    seam = WeldSeamDef(
        weld_id="W0001",
        label="W0001",
        points=[[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]],
        face_normal_a=np.array([0.0, 0.0, -1.0]),
        face_normal_b=np.array([0.0, 0.0, 1.0]),
    )

    guides, skipped = weld_pose_guide_catalog_for_pose_result(_PoseResult(), [seam])

    assert "W0001" in guides
    assert "W0001" not in skipped
    assert guides["W0001"].bisector_m is not None


def test_weld_pose_guides_from_point_cloud_override_sidecar_normals() -> None:
    x = np.linspace(0.0, 0.10, 30)
    y = np.linspace(0.004, 0.030, 10)
    z = np.linspace(0.004, 0.030, 10)
    cloud = np.vstack(
        [
            np.array([[xi, yi, 0.0] for xi in x for yi in y], dtype=np.float64),
            np.array([[xi, 0.0, zi] for xi in x for zi in z], dtype=np.float64),
        ]
    )
    seam_lines = {
        "W0001": np.array([[0.0, 0.0, 0.0], [0.10, 0.0, 0.0]], dtype=np.float64)
    }

    guides, skipped = weld_pose_guides_from_point_cloud_by_id(
        cloud,
        seam_lines,
        tangent_axis="x",
        travel_angle_deg=30.0,
    )

    assert "W0001" in guides
    assert skipped == {}
    assert guides["W0001"].travel_angle_deg == 30.0
    normals = [guides["W0001"].normal_a_m, guides["W0001"].normal_b_m]
    assert any(abs(float(np.dot(n, [0.0, 1.0, 0.0]))) > 0.98 for n in normals)
    assert any(abs(float(np.dot(n, [0.0, 0.0, 1.0]))) > 0.98 for n in normals)
