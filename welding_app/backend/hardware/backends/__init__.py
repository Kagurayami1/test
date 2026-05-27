"""Concrete vendor adapters live in this package (one module per vendor family)."""

from __future__ import annotations

from ..factories import register_camera_backend, register_robot_backend
from .rceshi_jaka_robot import RceshiJakaRobotBackend
from .rceshi_vsensor_camera import RceshiVsensorCameraBackend
from .rvc_camera import RvcCameraBackend
from .stub import StubCameraBackend, StubRobotBackend

_builtin_registered = False


def register_builtin_backends() -> None:
    """Register stub and bundled vendor adapter shells."""
    global _builtin_registered
    if _builtin_registered:
        return
    register_robot_backend(StubRobotBackend.key, StubRobotBackend)
    register_robot_backend(RceshiJakaRobotBackend.key, RceshiJakaRobotBackend)
    register_camera_backend(StubCameraBackend.key, StubCameraBackend)
    register_camera_backend(RceshiVsensorCameraBackend.key, RceshiVsensorCameraBackend)
    register_camera_backend(RvcCameraBackend.key, RvcCameraBackend)
    _builtin_registered = True


__all__ = [
    "register_builtin_backends",
    "StubRobotBackend",
    "StubCameraBackend",
    "RceshiJakaRobotBackend",
    "RceshiVsensorCameraBackend",
    "RvcCameraBackend",
]
