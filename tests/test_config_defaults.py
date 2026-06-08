from __future__ import annotations

from welding_app.config import (
    DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_BACKEND,
    WORKPIECE_POSES_DIR,
)


def test_rvc_is_default_camera_backend() -> None:
    assert DEFAULT_HARDWARE_CAMERA_BACKEND == "rvc"
    assert DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND == "rvc"


def test_workpiece_pose_selection_dir_is_runtime_relative() -> None:
    assert WORKPIECE_POSES_DIR.parts[-2:] == ("runtime", "workpiece_poses")
