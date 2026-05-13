"""Placeholder backends — no vendor SDK; safe for wiring UI and simulation-only paths."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from ..base import CameraBackend, RobotBackend
from ..exceptions import NotConnectedError, SDKNotIntegratedError
from ..types import Pose6


class StubRobotBackend(RobotBackend):
    key = "stub_robot"
    label = "占位机器人（无 SDK）"

    def __init__(self, **_kwargs: Any) -> None:
        self._connected = False

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def get_tcp_pose(self) -> Pose6:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")
        return Pose6.zeros()

    def move_joint_positions(self, radians: Sequence[float]) -> None:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")
        _ = radians


class StubCameraBackend(CameraBackend):
    key = "stub_camera"
    label = "占位相机（未接入 SDK）"

    def __init__(self, **_kwargs: Any) -> None:
        self._connected = False

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def capture_point_cloud_pcd(self, output_path: Path) -> Path:
        if not self._connected:
            raise NotConnectedError("stub_camera 未连接")
        raise SDKNotIntegratedError(
            "stub_camera 未接入真实相机 SDK；请在 hardware.backends 下新增厂商实现。"
        )
