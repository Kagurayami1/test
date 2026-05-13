"""Factory registry for robot and camera backends (extensible per vendor)."""

from __future__ import annotations

from typing import Any, Type

from .base import CameraBackend, RobotBackend
from .exceptions import BackendNotRegisteredError

_RobotRegistry: dict[str, Type[RobotBackend]] = {}
_CameraRegistry: dict[str, Type[CameraBackend]] = {}


def register_robot_backend(kind: str, cls: type[RobotBackend]) -> None:
    if not getattr(cls, "key", "") or cls.key != kind:
        raise ValueError(
            f"机器人后端注册 key 与类字段 key 不一致: registry={kind!r}, cls.key={getattr(cls, 'key', '')!r}"
        )
    _RobotRegistry[kind] = cls


def register_camera_backend(kind: str, cls: type[CameraBackend]) -> None:
    if not getattr(cls, "key", "") or cls.key != kind:
        raise ValueError(
            f"相机后端注册 key 与类字段 key 不一致: registry={kind!r}, cls.key={getattr(cls, 'key', '')!r}"
        )
    _CameraRegistry[kind] = cls


def create_robot(kind: str, **kwargs: Any) -> RobotBackend:
    try:
        ctor = _RobotRegistry[kind]
    except KeyError as exc:
        raise BackendNotRegisteredError(kind, family="机器人") from exc
    return ctor(**kwargs)


def create_camera(kind: str, **kwargs: Any) -> CameraBackend:
    try:
        ctor = _CameraRegistry[kind]
    except KeyError as exc:
        raise BackendNotRegisteredError(kind, family="相机") from exc
    return ctor(**kwargs)


def list_robot_backends() -> list[tuple[str, str]]:
    return [(k, v.label or k) for k, v in sorted(_RobotRegistry.items())]


def list_camera_backends() -> list[tuple[str, str]]:
    return [(k, v.label or k) for k, v in sorted(_CameraRegistry.items())]
