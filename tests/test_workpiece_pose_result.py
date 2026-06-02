from __future__ import annotations

import json
from pathlib import Path

import pytest

from welding_app.io.workpiece_pose_result import load_workpiece_pose_result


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


def test_load_workpiece_pose_result_rejects_non_robot_base_frame(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    json_path = _write_pose_json(tmp_path / "pose.json", stl_path, frame="camera")

    with pytest.raises(ValueError, match="robot_base"):
        load_workpiece_pose_result(json_path)


def test_load_workpiece_pose_result_rejects_missing_stl(tmp_path: Path) -> None:
    json_path = _write_pose_json(tmp_path / "pose.json", tmp_path / "missing.stl")

    with pytest.raises(FileNotFoundError, match="STL"):
        load_workpiece_pose_result(json_path)
