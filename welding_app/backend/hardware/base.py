"""Abstract robot / camera backends — implement one pair per vendor integration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar, Sequence

from .types import Pose6


class RobotBackend(ABC):
    """Robot control and telemetry. One concrete class per vendor / fieldbus."""

    key: ClassVar[str] = ""
    label: ClassVar[str] = ""

    @abstractmethod
    def connect(self) -> None:
        """Establish session (socket, SDK init, etc.)."""

    @abstractmethod
    def disconnect(self) -> None:
        """Release session and native handles."""

    @abstractmethod
    def is_connected(self) -> bool:
        """Return True if the backend is ready for motion / queries."""

    @abstractmethod
    def get_tcp_pose(self) -> Pose6:
        """Current tool-centre-point pose in the robot base frame."""

    def get_joint_positions_radians(self) -> Sequence[float] | None:
        """Actual joint angles in radians, base order; ``None`` if unsupported."""
        return None

    def move_joint_positions(self, radians: Sequence[float]) -> None:
        """Optional motion API; default raises to signal unsupported stub."""
        raise NotImplementedError(f"{type(self).__name__} 未实现关节运动接口")


class CameraBackend(ABC):
    """Depth / structured-light camera. One concrete class per vendor."""

    key: ClassVar[str] = ""
    label: ClassVar[str] = ""

    @abstractmethod
    def connect(self) -> None:
        """Open device / SDK session."""

    @abstractmethod
    def disconnect(self) -> None:
        """Close device / SDK session."""

    @abstractmethod
    def is_connected(self) -> bool:
        """Return True if ready to capture."""

    @abstractmethod
    def capture_point_cloud_pcd(self, output_path: Path) -> Path:
        """Capture a point cloud and write PCD to ``output_path``."""
