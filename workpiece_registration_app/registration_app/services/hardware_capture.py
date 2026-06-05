from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from welding_app.backend.hardware.app_runtime import (
    disconnect_persistent,
    get_persistent_camera,
    get_persistent_robot,
    persistent_connect,
)
from welding_app.config import (
    DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
    DEFAULT_HARDWARE_ROBOT_BACKEND,
    DEFAULT_HARDWARE_ROBOT_IP,
    GLOBAL_CAMERA_CAPTURE_PCD,
)


@dataclass(frozen=True, slots=True)
class HardwareConnectionSummary:
    robot_ok: bool
    camera_ok: bool
    robot_message: str
    camera_message: str

    @property
    def ok(self) -> bool:
        return self.robot_ok and self.camera_ok


@dataclass(frozen=True, slots=True)
class CaptureResult:
    pcd_path: Path
    tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float]


DEFAULT_CAPTURE_POSE_MM_DEG = (
    92.194,
    -532.580,
    346.372,
    -178.192,
    0.398,
    -91.758,
)
DEFAULT_CAPTURE_MOVE_SPEED_MM_S = 50.0


def connect_default_hardware() -> HardwareConnectionSummary:
    import welding_app.backend.hardware.backends  # noqa: F401

    bundle = persistent_connect(
        robot_backend=DEFAULT_HARDWARE_ROBOT_BACKEND,
        camera_backend=DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND,
        robot_ip=DEFAULT_HARDWARE_ROBOT_IP,
        camera_device_index=DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
    )
    robot_message = _probe_message(bundle.robot)
    camera_message = _probe_message(bundle.camera)
    return HardwareConnectionSummary(
        robot_ok=bool(bundle.robot.ok),
        camera_ok=bool(bundle.camera.ok),
        robot_message=robot_message,
        camera_message=camera_message,
    )


def move_robot_to_default_capture_pose() -> tuple[float, float, float, float, float, float]:
    robot = get_persistent_robot()
    if robot is None or not robot.is_connected():
        raise RuntimeError("机器人未连接，无法运动到拍照位置。")
    robot.move_tcp_pose_mm_deg(
        DEFAULT_CAPTURE_POSE_MM_DEG,
        speed_mm_s=DEFAULT_CAPTURE_MOVE_SPEED_MM_S,
    )
    return DEFAULT_CAPTURE_POSE_MM_DEG


def shutdown_hardware() -> None:
    disconnect_persistent()


def capture_shared_point_cloud_and_tcp(output_path: Path = GLOBAL_CAMERA_CAPTURE_PCD) -> CaptureResult:
    robot = get_persistent_robot()
    camera = get_persistent_camera()
    if robot is None or not robot.is_connected():
        raise RuntimeError("机器人未连接，无法读取拍照时 TCP。")
    if camera is None or not camera.is_connected():
        raise RuntimeError("相机未连接，无法采集点云。")

    pose = robot.get_tcp_pose()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    captured_path = Path(camera.capture_point_cloud_pcd(output_path))
    return CaptureResult(
        pcd_path=captured_path,
        tcp_xyzrpy_mm_deg=(
            float(pose.x),
            float(pose.y),
            float(pose.z),
            math.degrees(float(pose.rx)),
            math.degrees(float(pose.ry)),
            math.degrees(float(pose.rz)),
        ),
    )


def _probe_message(outcome: object) -> str:
    ok = bool(getattr(outcome, "ok", False))
    if ok:
        return str(getattr(outcome, "endpoint", "") or "").strip()
    return str(getattr(outcome, "detail", "") or "").strip()
