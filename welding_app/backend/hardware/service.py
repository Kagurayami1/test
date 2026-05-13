"""High-level session object for paired robot + camera (simulation backend entry)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .base import CameraBackend, RobotBackend
from .factories import create_camera, create_robot


@dataclass
class HardwareSession:
    """Holds one robot and one camera backend; use after ``register_*`` populated the factories."""

    robot: RobotBackend
    camera: CameraBackend

    @classmethod
    def create(
        cls,
        *,
        robot_backend: str,
        camera_backend: str,
        robot_params: dict[str, Any] | None = None,
        camera_params: dict[str, Any] | None = None,
    ) -> HardwareSession:
        return cls(
            robot=create_robot(robot_backend, **(robot_params or {})),
            camera=create_camera(camera_backend, **(camera_params or {})),
        )

    def connect_all(self) -> None:
        self.robot.connect()
        self.camera.connect()

    def disconnect_all(self) -> None:
        try:
            self.camera.disconnect()
        finally:
            self.robot.disconnect()
