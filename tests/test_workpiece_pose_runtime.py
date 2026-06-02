from __future__ import annotations

import json
from pathlib import Path

from welding_app.backend.simulation.workpiece_pose_runtime import resolve_model_xml_with_workpiece_pose
from welding_app.io.workpiece_pose_result import load_workpiece_pose_result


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
