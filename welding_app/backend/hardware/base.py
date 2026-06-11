"""Abstract robot / camera backends — implement one pair per vendor integration."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar, Mapping, Sequence

from .types import DeviceActionSpec, DeviceParameterSpec, Pose6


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

    def joint_command_limits_radians(self) -> Sequence[tuple[float, float]] | None:
        """Optional real-controller joint command limits in radians."""
        return None

    def move_joint_positions(self, radians: Sequence[float]) -> None:
        """Optional joint motion API; pose is absolute joint angles in radians."""
        raise NotImplementedError(f"{type(self).__name__} 未实现关节运动接口")

    def emergency_stop(self) -> None:
        """Immediately abort current robot motion if the backend supports it."""
        raise NotImplementedError(f"{type(self).__name__} 未实现运动中断接口")

    def move_tcp_pose_mm_deg(
        self,
        pose_mm_deg: Sequence[float],
        *,
        speed_mm_s: float | None = None,
    ) -> None:
        """Optional Cartesian TCP motion API; pose is X/Y/Z mm + Rx/Ry/Rz degrees."""
        _ = pose_mm_deg, speed_mm_s
        raise NotImplementedError(f"{type(self).__name__} 未实现 TCP 位姿运动接口")

    def status_fields(self) -> Mapping[str, Any]:
        """Optional status fields for device management screens."""
        return {"connected": self.is_connected()}

    def power_on(self) -> None:
        """Optional robot power-on command."""
        raise NotImplementedError(f"{type(self).__name__} 未实现机器人上电接口")

    def power_off(self) -> None:
        """Optional robot power-off command."""
        raise NotImplementedError(f"{type(self).__name__} 未实现机器人下电接口")

    def enable_robot(self) -> None:
        """Optional robot servo-enable command."""
        raise NotImplementedError(f"{type(self).__name__} 未实现机器人使能接口")

    def disable_robot(self) -> None:
        """Optional robot servo-disable command."""
        raise NotImplementedError(f"{type(self).__name__} 未实现机器人下使能接口")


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

    def status_fields(self) -> Mapping[str, Any]:
        """Optional status fields for device management screens."""
        return {"connected": self.is_connected()}

    def parameter_specs(self) -> Sequence[DeviceParameterSpec]:
        """Parameter schema for generic camera setting UI."""
        return ()

    def get_parameter_values(self) -> Mapping[str, Any]:
        """Current device parameter values; defaults mirror unsupported devices."""
        return {}

    def set_parameter_values(self, values: Mapping[str, Any]) -> None:
        """Apply generic device parameters."""
        raise NotImplementedError(f"{type(self).__name__} 未实现相机参数设置接口")

    def action_specs(self) -> Sequence[DeviceActionSpec]:
        """Available generic device actions for management screens."""
        return ()

    def run_action(self, key: str) -> None:
        """Run a generic camera action by key."""
        raise NotImplementedError(f"{type(self).__name__} 未实现相机动作：{key}")
