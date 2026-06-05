from __future__ import annotations

import math
from pathlib import Path
from types import SimpleNamespace

from registration_app.services import hardware_capture
from welding_app.backend.hardware.types import Pose6


class FakeRobot:
    def __init__(self) -> None:
        self.connected = True

    def is_connected(self) -> bool:
        return self.connected

    def get_tcp_pose(self) -> Pose6:
        return Pose6(100.0, 200.0, 300.0, 0.0, math.pi / 4.0, math.pi / 2.0)

    def move_tcp_pose_mm_deg(self, pose, *, speed_mm_s=None) -> None:
        self.moved_pose = tuple(float(v) for v in pose)
        self.moved_speed = speed_mm_s


class FakeCamera:
    def __init__(self) -> None:
        self.connected = True
        self.requested_path: Path | None = None

    def is_connected(self) -> bool:
        return self.connected

    def capture_point_cloud_pcd(self, output_path: Path) -> Path:
        self.requested_path = output_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("VERSION .7\n", encoding="utf-8")
        return output_path


def test_capture_shared_point_cloud_and_tcp_uses_shared_path_and_degrees(tmp_path, monkeypatch) -> None:
    robot = FakeRobot()
    camera = FakeCamera()
    output_path = tmp_path / "runtime" / "captured_point_clouds" / "global_camera_capture.pcd"
    monkeypatch.setattr(hardware_capture, "get_persistent_robot", lambda: robot)
    monkeypatch.setattr(hardware_capture, "get_persistent_camera", lambda: camera)

    result = hardware_capture.capture_shared_point_cloud_and_tcp(output_path)

    assert result.pcd_path == output_path
    assert camera.requested_path == output_path
    assert result.tcp_xyzrpy_mm_deg == (100.0, 200.0, 300.0, 0.0, 45.0, 90.0)


def test_capture_shared_point_cloud_and_tcp_requires_connected_devices(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(hardware_capture, "get_persistent_robot", lambda: None)
    monkeypatch.setattr(hardware_capture, "get_persistent_camera", lambda: FakeCamera())

    try:
        hardware_capture.capture_shared_point_cloud_and_tcp(tmp_path / "capture.pcd")
    except RuntimeError as exc:
        assert "机器人" in str(exc)
    else:
        raise AssertionError("expected disconnected robot to fail")


def test_move_robot_to_default_capture_pose_uses_connected_robot(monkeypatch) -> None:
    robot = FakeRobot()
    monkeypatch.setattr(hardware_capture, "get_persistent_robot", lambda: robot)

    pose = hardware_capture.move_robot_to_default_capture_pose()

    assert pose == hardware_capture.DEFAULT_CAPTURE_POSE_MM_DEG
    assert robot.moved_pose == hardware_capture.DEFAULT_CAPTURE_POSE_MM_DEG


def test_connect_default_hardware_uses_probe_detail_for_failures(monkeypatch) -> None:
    bundle = SimpleNamespace(
        robot=SimpleNamespace(ok=False, detail="robot failed", endpoint=""),
        camera=SimpleNamespace(ok=True, detail="", endpoint="camera-0"),
    )
    monkeypatch.setattr(hardware_capture, "persistent_connect", lambda **_kwargs: bundle)

    summary = hardware_capture.connect_default_hardware()

    assert not summary.ok
    assert summary.robot_message == "robot failed"
    assert summary.camera_message == "camera-0"


def test_connect_default_hardware_uses_device_management_camera_backend(monkeypatch) -> None:
    seen: dict[str, object] = {}

    def fake_connect(**kwargs):
        seen.update(kwargs)
        return SimpleNamespace(
            robot=SimpleNamespace(ok=True, detail="", endpoint="192.168.1.10"),
            camera=SimpleNamespace(ok=True, detail="", endpoint="rvc-0"),
        )

    monkeypatch.setattr(hardware_capture, "persistent_connect", fake_connect)

    summary = hardware_capture.connect_default_hardware()

    assert summary.ok
    assert seen["camera_backend"] == "rvc"
