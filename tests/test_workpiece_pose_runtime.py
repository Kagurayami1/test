from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from welding_app.backend.simulation.workpiece_pose_runtime import (
    mesh_path_for_mujoco,
    mujoco_body_pose_from_pose_result,
    resolve_model_xml_with_workpiece_pose,
    workpiece_transform_matrix_in_mujoco,
)
from welding_app.io.workpiece_pose_result import (
    LoadedWorkpiecePoseResult,
    WorkpieceRegistrationMetrics,
    load_workpiece_pose_result,
)


def test_resolve_model_xml_with_workpiece_pose_appends_mesh_body(tmp_path: Path) -> None:
    model_xml = tmp_path / "robot.xml"
    model_xml.write_text(
        '<mujoco model="robot"><asset></asset><worldbody></worldbody></mujoco>',
        encoding="utf-8",
    )
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    pose_json = tmp_path / "pose.json"
    pose_json.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "workpiece_id": "WPS-001",
                "workpiece_name": "part",
                "stl_path": str(stl_path),
                "frame": "robot_base",
                "transform_4x4": [
                    [1.0, 0.0, 0.0, 100.0],
                    [0.0, 1.0, 0.0, 200.0],
                    [0.0, 0.0, 1.0, 300.0],
                    [0.0, 0.0, 0.0, 1.0],
                ],
                "pos_mm": [100.0, 200.0, 300.0],
                "quat_wxyz": [1.0, 0.0, 0.0, 0.0],
                "registration": {
                    "coarse_method": "manual",
                    "fine_method": "none",
                    "fitness": 0.0,
                    "rmse_mm": 0.0,
                    "source_point_count": 1,
                    "sampled_stl_point_count": 1,
                    "duration_ms": 0,
                },
                "created_at": "2026-06-02T16:20:00+08:00",
            }
        ),
        encoding="utf-8",
    )
    result = load_workpiece_pose_result(pose_json)

    runtime_xml = resolve_model_xml_with_workpiece_pose(model_xml, "jaka_A5", result)
    text = runtime_xml.read_text(encoding="utf-8")

    assert "registered_workpiece_mesh" in text
    assert 'pos="0.1 0.2 0.3"' in text
    assert 'quat="1 0 0 0"' in text
    assert 'scale="0.001 0.001 0.001"' in text
    assert 'name="registered_workpiece_geom"' in text
    assert 'contype="1"' in text
    assert 'conaffinity="1"' in text


def test_resolve_model_xml_with_workpiece_pose_keeps_include_paths_beside_scene(
    tmp_path: Path,
) -> None:
    asset_dir = tmp_path / "jaka_A5_rvbust"
    asset_dir.mkdir()
    (asset_dir / "robot.xml").write_text(
        '<mujoco model="robot"><worldbody></worldbody></mujoco>',
        encoding="utf-8",
    )
    scene_xml = asset_dir / "scene.xml"
    scene_xml.write_text(
        '<mujoco model="scene"><include file="robot.xml"/><worldbody></worldbody></mujoco>',
        encoding="utf-8",
    )

    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    pose_json = tmp_path / "pose.json"
    pose_json.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "workpiece_id": "WPS-001",
                "workpiece_name": "part",
                "stl_path": str(stl_path),
                "frame": "robot_base",
                "transform_4x4": [
                    [1.0, 0.0, 0.0, 0.0],
                    [0.0, 1.0, 0.0, 0.0],
                    [0.0, 0.0, 1.0, 0.0],
                    [0.0, 0.0, 0.0, 1.0],
                ],
                "pos_mm": [0.0, 0.0, 0.0],
                "quat_wxyz": [1.0, 0.0, 0.0, 0.0],
                "registration": {
                    "coarse_method": "manual",
                    "fine_method": "none",
                    "fitness": 0.0,
                    "rmse_mm": 0.0,
                    "source_point_count": 1,
                    "sampled_stl_point_count": 1,
                    "duration_ms": 0,
                },
                "created_at": "2026-06-02T16:20:00+08:00",
            }
        ),
        encoding="utf-8",
    )
    result = load_workpiece_pose_result(pose_json)

    runtime_xml = resolve_model_xml_with_workpiece_pose(scene_xml, "jaka_A5_rvbust", result)
    text = runtime_xml.read_text(encoding="utf-8")

    assert runtime_xml == asset_dir / "scene_registered_workpiece.xml"
    assert 'file="robot.xml"' in text


def test_inject_workpiece_pose_respects_collision_setting(tmp_path: Path) -> None:
    model_xml = tmp_path / "robot.xml"
    model_xml.write_text(
        '<mujoco model="robot"><asset></asset><worldbody></worldbody></mujoco>',
        encoding="utf-8",
    )
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    result = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=stl_path,
        frame="robot_base",
        transform_4x4=np.eye(4),
        pos_mm=[0.0, 0.0, 0.0],
        quat_wxyz=[1.0, 0.0, 0.0, 0.0],
        registration=WorkpieceRegistrationMetrics(
            coarse_method="manual",
            fine_method="none",
            fitness=0.0,
            rmse_mm=0.0,
            source_point_count=1,
            sampled_stl_point_count=1,
            duration_ms=0,
        ),
        collision_enabled=False,
    )

    from welding_app.backend.simulation.workpiece_pose_runtime import inject_workpiece_pose

    output_path = tmp_path / "out.xml"
    inject_workpiece_pose(model_xml, output_path, result)
    text = output_path.read_text(encoding="utf-8")

    assert 'contype="0"' in text
    assert 'conaffinity="0"' in text


def test_inject_workpiece_pose_uses_collision_proxy_when_available(tmp_path: Path) -> None:
    model_xml = tmp_path / "robot.xml"
    model_xml.write_text(
        '<mujoco model="robot"><asset></asset><worldbody></worldbody></mujoco>',
        encoding="utf-8",
    )
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    (tmp_path / "part.collision.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "units": "mm",
                "parts": [
                    {
                        "name": "base_plate",
                        "type": "box",
                        "pos": [10.0, 20.0, 30.0],
                        "quat": [1.0, 0.0, 0.0, 0.0],
                        "size": [100.0, 40.0, 6.0],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    result = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=stl_path,
        frame="robot_base",
        transform_4x4=np.eye(4),
        pos_mm=[0.0, 0.0, 0.0],
        quat_wxyz=[1.0, 0.0, 0.0, 0.0],
        registration=WorkpieceRegistrationMetrics(
            coarse_method="manual",
            fine_method="none",
            fitness=0.0,
            rmse_mm=0.0,
            source_point_count=1,
            sampled_stl_point_count=1,
            duration_ms=0,
        ),
        collision_enabled=True,
    )

    from welding_app.backend.simulation.workpiece_pose_runtime import inject_workpiece_pose

    output_path = tmp_path / "out.xml"
    inject_workpiece_pose(model_xml, output_path, result)
    text = output_path.read_text(encoding="utf-8")

    assert 'name="registered_workpiece_geom"' in text
    assert 'name="registered_workpiece_collision_base_plate"' in text
    assert 'type="box"' in text
    assert 'pos="0.01 0.02 0.03"' in text
    assert 'size="0.05 0.02 0.003"' in text
    assert 'name="registered_workpiece_geom" type="mesh" mesh="registered_workpiece_mesh" rgba="0.15 0.7 1.0 1" group="2" contype="0" conaffinity="0"' in text
    assert 'name="registered_workpiece_collision_base_plate" type="box" pos="0.01 0.02 0.03" quat="1 0 0 0" size="0.05 0.02 0.003" rgba="1 0.65 0 0.12" group="3" contype="1" conaffinity="1"' in text


def test_mesh_path_for_mujoco_caches_non_ascii_paths(tmp_path: Path) -> None:
    stl_path = tmp_path / "工件.stl"
    stl_path.write_bytes(b"\x00" * 84)  # minimal binary STL header size

    cached = mesh_path_for_mujoco(stl_path)

    assert cached.is_file()
    assert cached.as_posix().isascii()
    assert cached.read_bytes() == stl_path.read_bytes()
    assert cached == mesh_path_for_mujoco(stl_path)


def test_mesh_path_for_mujoco_normalizes_valid_non_ascii_stl(tmp_path: Path) -> None:
    import pyvista as pv

    stl_path = tmp_path / "减速机支座.stl"
    pv.Cube().triangulate().save(str(stl_path), binary=True)

    cached = mesh_path_for_mujoco(stl_path)

    assert cached.is_file()
    assert cached.as_posix().isascii()
    assert pv.read(str(cached)).n_points > 0


def test_mujoco_body_pose_uses_transform_4x4_and_overlay_offset(tmp_path: Path) -> None:
    overlay_path = tmp_path / "overlay.json"
    overlay_path.write_text(
        json.dumps({"offset_m": [0.01, -0.02, 0.03]}),
        encoding="utf-8",
    )
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = [100.0, 200.0, 300.0]
    result = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=tmp_path / "part.stl",
        frame="robot_base",
        transform_4x4=transform,
        pos_mm=[999.0, 999.0, 999.0],
        quat_wxyz=[0.0, 1.0, 0.0, 0.0],
        registration=WorkpieceRegistrationMetrics(
            coarse_method="manual",
            fine_method="none",
            fitness=0.0,
            rmse_mm=0.0,
            source_point_count=1,
            sampled_stl_point_count=1,
            duration_ms=0,
        ),
    )

    pos_m, quat_wxyz = mujoco_body_pose_from_pose_result(
        result,
        overlay_config_path=overlay_path,
    )

    assert np.allclose(pos_m, [0.11, 0.18, 0.33])
    assert np.allclose(quat_wxyz, [1.0, 0.0, 0.0, 0.0])

    stl_point_mm = np.array([[0.0, 0.0, 0.0]])
    body_matrix = workpiece_transform_matrix_in_mujoco(
        result,
        overlay_config_path=overlay_path,
    )
    local_m = stl_point_mm * 0.001
    homogeneous = np.column_stack((local_m, np.ones(1)))
    world = (body_matrix @ homogeneous.T).T[:, :3]
    assert np.allclose(world[0], pos_m)


def test_mujoco_body_pose_applies_local_yaw_without_moving_origin(tmp_path: Path) -> None:
    overlay_path = tmp_path / "overlay.json"
    overlay_path.write_text(json.dumps({"local_yaw_deg": 90}), encoding="utf-8")
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = [1000.0, 0.0, 0.0]
    result = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=tmp_path / "part.stl",
        frame="robot_base",
        transform_4x4=transform,
        pos_mm=[1000.0, 0.0, 0.0],
        quat_wxyz=[1.0, 0.0, 0.0, 0.0],
        registration=WorkpieceRegistrationMetrics(
            coarse_method="manual",
            fine_method="none",
            fitness=0.0,
            rmse_mm=0.0,
            source_point_count=1,
            sampled_stl_point_count=1,
            duration_ms=0,
        ),
    )

    pos_m, quat_wxyz = mujoco_body_pose_from_pose_result(
        result,
        overlay_config_path=overlay_path,
    )

    np.testing.assert_allclose(pos_m, [1.0, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(
        quat_wxyz,
        [np.sqrt(0.5), 0.0, 0.0, np.sqrt(0.5)],
        atol=1e-12,
    )


def test_mujoco_body_pose_places_cached_workpiece_vertices_in_sim_frame() -> None:
    import mujoco
    import pyvista as pv

    cached = mesh_path_for_mujoco(
        Path("runtime/workpiece_meshes/21a8ce7687539be1.stl")
    )
    if not cached.is_file():
        pytest.skip("Cached workpiece STL not available.")

    transform = np.eye(4, dtype=float)
    transform[:3, 3] = [400.0, -150.0, 80.0]
    result = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=cached,
        frame="robot_base",
        transform_4x4=transform,
        pos_mm=[400.0, -150.0, 80.0],
        quat_wxyz=[1.0, 0.0, 0.0, 0.0],
        registration=WorkpieceRegistrationMetrics(
            coarse_method="manual",
            fine_method="none",
            fitness=0.0,
            rmse_mm=0.0,
            source_point_count=1,
            sampled_stl_point_count=1,
            duration_ms=0,
        ),
    )
    pos_m, quat_wxyz = mujoco_body_pose_from_pose_result(result)
    matrix_m = workpiece_transform_matrix_in_mujoco(result)
    stl_pts_m = np.asarray(pv.read(str(cached)).points, dtype=float) * 0.001
    expected = (np.column_stack([stl_pts_m, np.ones(len(stl_pts_m))]) @ matrix_m.T)[:, :3]

    xml = (
        "<mujoco><asset><mesh name=\"m\" file=\""
        + cached.resolve().as_posix()
        + "\" scale=\"0.001 0.001 0.001\"/></asset><worldbody>"
        + f"<body pos=\"{' '.join(map(str, pos_m))}\" quat=\"{' '.join(map(str, quat_wxyz))}\">"
        + "<geom type=\"mesh\" mesh=\"m\"/></body></worldbody></mujoco>"
    )
    model = mujoco.MjModel.from_xml_string(xml)
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    vertadr = int(model.mesh_vertadr[0])
    vertnum = int(model.mesh_vertnum[0])
    verts = np.asarray(
        model.mesh_vert[vertadr : vertadr + vertnum],
        dtype=float,
    ).reshape(-1, 3)
    geom_xmat = data.geom_xmat[0].reshape(3, 3)
    geom_xpos = data.geom_xpos[0]
    world = (geom_xmat @ verts.T).T + geom_xpos

    from scipy.spatial import cKDTree

    tree = cKDTree(expected)
    distances, _ = tree.query(world, k=1)
    assert float(np.median(distances)) < 1e-6


def test_inject_workpiece_pose_applies_camera_flip_mesh_scale(tmp_path: Path) -> None:
    overlay_path = tmp_path / "overlay.json"
    overlay_path.write_text(json.dumps({"camera_flip_z": True}), encoding="utf-8")
    model_xml = tmp_path / "robot.xml"
    model_xml.write_text(
        '<mujoco model="robot"><asset></asset><worldbody></worldbody></mujoco>',
        encoding="utf-8",
    )
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    result = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=stl_path,
        frame="robot_base",
        transform_4x4=np.eye(4),
        pos_mm=[0.0, 0.0, 0.0],
        quat_wxyz=[1.0, 0.0, 0.0, 0.0],
        registration=WorkpieceRegistrationMetrics(
            coarse_method="manual",
            fine_method="none",
            fitness=0.0,
            rmse_mm=0.0,
            source_point_count=1,
            sampled_stl_point_count=1,
            duration_ms=0,
        ),
        mesh_scale_signs=(1.0, 1.0, -1.0),
    )

    from welding_app.backend.simulation.workpiece_pose_runtime import inject_workpiece_pose

    output_path = tmp_path / "out.xml"
    inject_workpiece_pose(model_xml, output_path, result)
    text = output_path.read_text(encoding="utf-8")
    assert 'scale="0.001 0.001 -0.001"' in text
