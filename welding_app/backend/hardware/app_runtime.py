"""Process-wide persistent robot / camera sessions for real workflows.

UI 周期任务只调用 :func:`peek_persistent_status` 做轻量检查（如读 TCP），
不再 login/logout，避免与业务抢占 SDK 会话。
"""

from __future__ import annotations

import threading
from typing import Callable, Optional, TypeVar

from .base import CameraBackend, RobotBackend
from .exceptions import HardwareError, NotConnectedError
from .factories import create_camera, create_robot
from .status_probe import HardwareProbeBundle, ProbeOutcome

_lock = threading.Lock()
_robot: Optional[RobotBackend] = None
_camera: Optional[CameraBackend] = None
_robot_backend: str = ""
_camera_backend: str = ""
_robot_ip: str = ""
_camera_device_index: int = 0
TBackend = TypeVar("TBackend")


def persistent_connect(
    *,
    robot_backend: str,
    camera_backend: str,
    robot_ip: str,
    camera_device_index: int = 0,
) -> HardwareProbeBundle:
    """Build and keep configured robot/camera sessions; replaces any old session."""
    global _robot, _camera, _robot_backend, _camera_backend, _robot_ip, _camera_device_index

    disconnect_persistent()

    r, robot_out = _connect_backend(
        lambda: create_robot(robot_backend, ip=robot_ip),
        endpoint=lambda device: robot_ip,
    )
    c, camera_out = _connect_backend(
        lambda: create_camera(camera_backend, device_index=camera_device_index),
        endpoint=lambda device: str(getattr(device, "last_connected_endpoint", "") or "").strip()
        or f"设备索引 {camera_device_index}",
    )

    with _lock:
        _robot = r
        _camera = c
        _robot_backend = robot_backend
        _camera_backend = camera_backend
        _robot_ip = robot_ip
        _camera_device_index = camera_device_index

    return HardwareProbeBundle(
        robot=robot_out,
        camera=camera_out,
        robot_backend=robot_backend,
        camera_backend=camera_backend,
        robot_ip=robot_ip,
        camera_device_index=camera_device_index,
    )


def persistent_connect_robot(*, robot_backend: str, robot_ip: str) -> ProbeOutcome:
    """Connect or replace only the process-wide robot session."""
    global _robot, _robot_backend, _robot_ip
    with _lock:
        old = _robot
        _robot = None
    if old is not None:
        try:
            old.disconnect()
        except Exception:
            pass
    r, robot_out = _connect_backend(
        lambda: create_robot(robot_backend, ip=robot_ip),
        endpoint=lambda device: robot_ip,
    )
    with _lock:
        _robot = r
        _robot_backend = robot_backend
        _robot_ip = robot_ip
    return robot_out


def persistent_connect_camera(*, camera_backend: str, camera_device_index: int = 0) -> ProbeOutcome:
    """Connect or replace only the process-wide camera session."""
    global _camera, _camera_backend, _camera_device_index
    with _lock:
        old = _camera
        _camera = None
    if old is not None:
        try:
            old.disconnect()
        except Exception:
            pass
    c, camera_out = _connect_backend(
        lambda: create_camera(camera_backend, device_index=camera_device_index),
        endpoint=lambda device: str(getattr(device, "last_connected_endpoint", "") or "").strip()
        or f"设备索引 {camera_device_index}",
    )
    with _lock:
        _camera = c
        _camera_backend = camera_backend
        _camera_device_index = camera_device_index
    return camera_out


def _connect_backend(
    factory: Callable[[], TBackend],
    *,
    endpoint: Callable[[TBackend], str],
) -> tuple[TBackend | None, ProbeOutcome]:
    try:
        device = factory()
        device.connect()
        return device, ProbeOutcome(True, "", endpoint=endpoint(device))
    except Exception as exc:  # noqa: BLE001
        return None, ProbeOutcome(False, str(exc).strip() or type(exc).__name__)


def disconnect_persistent() -> None:
    """释放机器人与相机（退出应用或整机重连前调用）。"""
    global _robot, _camera

    with _lock:
        c = _camera
        r = _robot
        _camera = None
        _robot = None

    if c is not None:
        try:
            c.disconnect()
        except Exception:
            pass
    if r is not None:
        try:
            r.disconnect()
        except Exception:
            pass


def disconnect_persistent_robot() -> None:
    global _robot
    with _lock:
        r = _robot
        _robot = None
    if r is not None:
        try:
            r.disconnect()
        except Exception:
            pass


def disconnect_persistent_camera() -> None:
    global _camera
    with _lock:
        c = _camera
        _camera = None
    if c is not None:
        try:
            c.disconnect()
        except Exception:
            pass


def get_persistent_robot() -> RobotBackend | None:
    """业务线程取机器人实例；可能为 ``None`` 或尚未 ``connect()``。"""
    with _lock:
        return _robot


def get_persistent_camera() -> CameraBackend | None:
    with _lock:
        return _camera


def peek_persistent_status() -> HardwareProbeBundle:
    """在**不断开**的前提下推断在线状态（机器人多读一次 TCP 作探活）。"""
    with _lock:
        r = _robot
        c = _camera
        rkind = _robot_backend
        ckind = _camera_backend
        rip = _robot_ip or ""
        cidx = _camera_device_index

    robot_out: ProbeOutcome
    if r is None or not r.is_connected():
        robot_out = ProbeOutcome(False, "未连接")
    else:
        try:
            r.get_tcp_pose()
            robot_out = ProbeOutcome(True, "", endpoint=rip)
        except (HardwareError, NotConnectedError, OSError, RuntimeError) as exc:
            robot_out = ProbeOutcome(False, str(exc).strip() or type(exc).__name__)

    camera_out: ProbeOutcome
    if c is None or not c.is_connected():
        camera_out = ProbeOutcome(False, "未连接")
    else:
        endpoint = ""
        raw = getattr(c, "last_connected_endpoint", "") or ""
        endpoint = str(raw).strip()
        camera_out = ProbeOutcome(True, "", endpoint=endpoint or f"设备索引 {cidx}")

    return HardwareProbeBundle(
        robot=robot_out,
        camera=camera_out,
        robot_backend=rkind,
        camera_backend=ckind,
        robot_ip=rip,
        camera_device_index=cidx,
    )
        
