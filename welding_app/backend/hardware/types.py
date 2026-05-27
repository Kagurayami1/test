"""Shared value types for hardware backends (robot pose, specs, etc.)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence


@dataclass(frozen=True, slots=True)
class Pose6:
    """End-effector pose: x, y, z (length unit) + Rx, Ry, Rz (angle unit).

    Angle convention is defined by the concrete robot backend; callers must
    consult that backend's documentation. Stub backends use radians for
    rotation components for simplicity.
    """

    x: float
    y: float
    z: float
    rx: float
    ry: float
    rz: float

    @classmethod
    def zeros(cls) -> Pose6:
        return cls(0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


@dataclass(frozen=True, slots=True)
class RobotConnectSpec:
    """Connection parameters for a robot backend (extensible per vendor)."""

    backend_key: str
    params: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class CameraConnectSpec:
    """Connection parameters for a camera backend (extensible per vendor)."""

    backend_key: str
    params: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class DeviceParameterSpec:
    """Generic device parameter descriptor consumed by the device management UI."""

    key: str
    label: str
    value_type: Literal["float", "int", "bool", "choice", "text"]
    default: Any
    minimum: float | None = None
    maximum: float | None = None
    step: float = 1.0
    unit: str = ""
    choices: tuple[tuple[Any, str], ...] = ()


@dataclass(frozen=True, slots=True)
class DeviceActionSpec:
    """Generic device action descriptor consumed by device management UI."""

    key: str
    label: str
    description: str = ""


def joint_vector(values: Sequence[float]) -> tuple[float, ...]:
    return tuple(float(v) for v in values)


def ensure_parent_dir(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
