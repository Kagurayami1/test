from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from welding_app.io.workpiece_pose_result import (
    LoadedWorkpiecePoseResult,
    load_workpiece_pose_result,
    resolve_pose_result_to_robot_base,
)


def _write_pose_json(path: Path, stl_path: Path, frame: str = "robot_base") -> Path:
    payload = {
        "schema_version": 1,
        "workpiece_id": "WPS-001",
        "workpiece_name": "part",
        "stl_path": str(stl_path),
        "frame": frame,
        "transform_4x4": [
            [1.0, 0.0, 0.0, 10.0],
            [0.0, 1.0, 0.0, 20.0],
            [0.0, 0.0, 1.0, 30.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        "pos_mm": [10.0, 20.0, 30.0],
        "quat_wxyz": [1.0, 0.0, 0.0, 0.0],
        "registration": {
            "coarse_method": "manual",
            "fine_method": "icp_point_to_plane",
            "fitness": 0.9,
            "rmse_mm": 0.5,
            "source_point_count": 100,
            "sampled_stl_point_count": 80,
            "duration_ms": 120,
        },
        "created_at": "2026-06-02T16:20:00+08:00",
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_load_workpiece_pose_result_accepts_valid_json(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    json_path = _write_pose_json(tmp_path / "pose.json", stl_path)

    result = load_workpiece_pose_result(json_path)

    assert result.workpiece_id == "WPS-001"
    assert result.frame == "robot_base"
    assert result.pos_mm == [10.0, 20.0, 30.0]
    assert result.registration.fitness == 0.9
    assert result.collision_enabled is True


def test_load_workpiece_pose_result_accepts_disabled_collision(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    json_path = _write_pose_json(tmp_path / "pose.json", stl_path)
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    payload["simulation"] = {"collision_enabled": False}
    json_path.write_text(json.dumps(payload), encoding="utf-8")

    result = load_workpiece_pose_result(json_path)

    assert result.collision_enabled is False


def test_load_workpiece_pose_result_accepts_camera_frame(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    json_path = _write_pose_json(tmp_path / "pose.json", stl_path, frame="camera")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    payload["capture_tcp_xyzrpy_mm_deg"] = [100.0, 200.0, 300.0, 0.0, 0.0, 90.0]
    json_path.write_text(json.dumps(payload), encoding="utf-8")

    result = load_workpiece_pose_result(json_path)

    assert result.frame == "camera"
    assert result.capture_tcp_xyzrpy_mm_deg == (100.0, 200.0, 300.0, 0.0, 0.0, 90.0)


def test_resolve_pose_result_to_robot_base_applies_camera_flip(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    handeye = tmp_path / "EHMatrix.txt"
    handeye.write_text(
        "\n".join(["1", "0", "0", "0", "0", "1", "0", "0", "0", "0", "1", "0", "0", "0", "0", "1"]),
        encoding="utf-8",
    )
    overlay_path = tmp_path / "overlay.json"
    overlay_path.write_text(
        json.dumps({"camera_flip_z": True}),
        encoding="utf-8",
    )
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = [1.0, 2.0, 3.0]
    camera_pose = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=stl_path,
        frame="camera",
        transform_4x4=transform,
        pos_mm=[1.0, 2.0, 3.0],
        quat_wxyz=[1.0, 0.0, 0.0, 0.0],
        registration=_registration_metrics(),
        capture_tcp_xyzrpy_mm_deg=(100.0, 200.0, 300.0, 0.0, 0.0, 0.0),
    )

    resolved = resolve_pose_result_to_robot_base(
        camera_pose,
        handeye_path=handeye,
        overlay_config_path=overlay_path,
    )

    from welding_app.backend.vision.math_utils import transform_points
    from welding_app.backend.vision.overlay_config import (
        PointCloudOverlayConfig,
        apply_camera_frame_fixes,
    )
    from welding_app.backend.vision.point_cloud_alignment import camera_points_to_robot_base

    stl_origin = np.array([[0.0, 0.0, 0.0]])
    camera_point = transform_points(stl_origin, transform)[0]
    flipped_camera = apply_camera_frame_fixes(
        camera_point.reshape(1, 3),
        PointCloudOverlayConfig(camera_flip_z=True),
    )
    expected = camera_points_to_robot_base(
        flipped_camera,
        robot_tcp_xyzrpy=(100.0, 200.0, 300.0, 0.0, 0.0, 0.0),
        handeye_t_e_c=np.eye(4),
        point_unit="mm",
        output_unit="mm",
    )
    actual = transform_points(stl_origin, resolved.transform_4x4)
    np.testing.assert_allclose(actual, expected, atol=1e-6)
    assert resolved.mesh_scale_signs == (1.0, 1.0, -1.0)


def test_resolve_pose_result_to_robot_base_skips_camera_flip_for_robot_base(
    tmp_path: Path,
) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    overlay_path = tmp_path / "overlay.json"
    overlay_path.write_text(json.dumps({"camera_flip_z": True}), encoding="utf-8")
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = [10.0, 20.0, 30.0]
    base_pose = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=stl_path,
        frame="robot_base",
        transform_4x4=transform,
        pos_mm=[10.0, 20.0, 30.0],
        quat_wxyz=[1.0, 0.0, 0.0, 0.0],
        registration=_registration_metrics(),
    )

    resolved = resolve_pose_result_to_robot_base(
        base_pose,
        overlay_config_path=overlay_path,
    )

    np.testing.assert_allclose(resolved.transform_4x4, transform)


def test_resolve_pose_result_to_robot_base_applies_handeye(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    handeye = tmp_path / "EHMatrix.txt"
    handeye.write_text(
        "\n".join(["1", "0", "0", "0", "0", "1", "0", "0", "0", "0", "1", "0", "0", "0", "0", "1"]),
        encoding="utf-8",
    )
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = [1.0, 2.0, 3.0]
    camera_pose = LoadedWorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=stl_path,
        frame="camera",
        transform_4x4=transform,
        pos_mm=[1.0, 2.0, 3.0],
        quat_wxyz=[1.0, 0.0, 0.0, 0.0],
        registration=_registration_metrics(),
        capture_tcp_xyzrpy_mm_deg=(100.0, 200.0, 300.0, 0.0, 0.0, 90.0),
    )

    resolved = resolve_pose_result_to_robot_base(
        camera_pose,
        handeye_path=handeye,
    )

    assert resolved.frame == "robot_base"
    from welding_app.backend.vision.math_utils import transform_points
    from welding_app.backend.vision.point_cloud_alignment import camera_points_to_robot_base

    camera_point = transform_points(np.array([[0.0, 0.0, 0.0]]), transform)[0]
    expected = camera_points_to_robot_base(
        camera_point.reshape(1, 3),
        robot_tcp_xyzrpy=(100.0, 200.0, 300.0, 0.0, 0.0, 90.0),
        handeye_t_e_c=np.eye(4),
        point_unit="mm",
        output_unit="mm",
    )
    actual = transform_points(np.array([[0.0, 0.0, 0.0]]), resolved.transform_4x4)
    np.testing.assert_allclose(actual, expected, atol=1e-6)


def _registration_metrics():
    from welding_app.io.workpiece_pose_result import WorkpieceRegistrationMetrics

    return WorkpieceRegistrationMetrics(
        coarse_method="manual",
        fine_method="none",
        fitness=0.0,
        rmse_mm=0.0,
        source_point_count=1,
        sampled_stl_point_count=1,
        duration_ms=0,
    )


def test_load_workpiece_pose_result_rejects_unknown_frame(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    json_path = _write_pose_json(tmp_path / "pose.json", stl_path, frame="world")

    with pytest.raises(ValueError, match="frame"):
        load_workpiece_pose_result(json_path)


def test_load_workpiece_pose_result_rejects_missing_stl(tmp_path: Path) -> None:
    json_path = _write_pose_json(tmp_path / "pose.json", tmp_path / "missing.stl")

    with pytest.raises(FileNotFoundError, match="STL"):
        load_workpiece_pose_result(json_path)
