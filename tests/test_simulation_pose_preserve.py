from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QWidget

from welding_app.backend.simulation.interactive_arm_demo import AVAILABLE_MODELS
from welding_app.backend.simulation.robot_demo_pyside6 import MuJoCoGLWidget
from welding_app.backend.simulation.workpiece_pose_runtime import resolve_model_xml_with_workpiece_pose
from welding_app.config import ASSET_ROOT
from welding_app.io.workpiece_pose_result import load_workpiece_pose_result


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_reload_model_preserve_pose_keeps_joint_angles(qapp, tmp_path: Path) -> None:
    _ = qapp
    parent = QWidget()
    widget = MuJoCoGLWidget(parent)
    model_key = "jaka_A5_rvbust"
    config = AVAILABLE_MODELS[model_key]
    base_xml = ASSET_ROOT / config["xml_file"]

    widget.initialize_simulation(base_xml, config, model_key)
    core = widget.core
    off = core.qpos_offset
    target = np.array([0.3, -0.5, 0.8, -0.2, 1.1, -0.4], dtype=np.float64)
    core.data.qpos[off : off + core.num_joints] = target
    core.control_state.manual_targets = target.copy()
    import mujoco

    mujoco.mj_forward(core.model, core.data)

    stl_path = ASSET_ROOT / "jaka_A5_rvbust" / "assets" / "base_link.stl"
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
    pose_result = load_workpiece_pose_result(pose_json)
    runtime_xml = resolve_model_xml_with_workpiece_pose(base_xml, model_key, pose_result)

    saved_camera = (
        float(widget.camera.distance),
        float(widget.camera.azimuth),
        float(widget.camera.elevation),
        np.asarray(widget.camera.lookat, dtype=np.float64).copy(),
    )
    widget.reload_model_preserve_pose(runtime_xml, config, model_key)

    restored = np.asarray(
        widget.core.data.qpos[off : off + widget.core.num_joints],
        dtype=np.float64,
    )
    assert np.allclose(restored, target, atol=1e-9)
    assert widget.core.model.nbody >= 9
    assert float(widget.camera.distance) == pytest.approx(saved_camera[0])
    assert float(widget.camera.azimuth) == pytest.approx(saved_camera[1])
