"""Synchronous hardware probes (short connect/disconnect)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .factories import create_camera, create_robot


class _Connectable(Protocol):
    def connect(self) -> None: ...

    def disconnect(self) -> None: ...


@dataclass(frozen=True, slots=True)
class ProbeOutcome:
    ok: bool
    detail: str
    # 成功时：机器人填 IP；相机填「名称@地址」等；失败时为空
    endpoint: str = ""


@dataclass(frozen=True, slots=True)
class HardwareProbeBundle:
    robot: ProbeOutcome
    camera: ProbeOutcome
    robot_backend: str = ""
    camera_backend: str = ""
    robot_ip: str = ""
    camera_device_index: int = 0

    @property
    def bus_ok(self) -> bool:
        return self.robot.ok and self.camera.ok


def probe_robot(kind: str, *, ip: str) -> ProbeOutcome:
    """Try connect/disconnect on a configured robot backend."""
    robot = None
    try:
        robot = create_robot(kind, ip=ip)
        robot.connect()
        return ProbeOutcome(True, "", endpoint=ip)
    except Exception as exc:  # noqa: BLE001
        return ProbeOutcome(False, str(exc).strip() or type(exc).__name__)
    finally:
        _disconnect_quietly(robot)


def probe_camera(kind: str, *, device_index: int = 0) -> ProbeOutcome:
    """Try connect/disconnect on a configured camera backend."""
    cam = None
    try:
        cam = create_camera(kind, device_index=device_index)
        cam.connect()
        endpoint = str(getattr(cam, "last_connected_endpoint", "") or "").strip()
        if not endpoint:
            endpoint = f"设备索引 {device_index}"
        return ProbeOutcome(True, "", endpoint=endpoint)
    except Exception as exc:  # noqa: BLE001
        return ProbeOutcome(False, str(exc).strip() or type(exc).__name__)
    finally:
        _disconnect_quietly(cam)


def probe_hardware_bundle(
    *,
    robot_backend: str,
    camera_backend: str,
    robot_ip: str,
    camera_device_index: int = 0,
) -> HardwareProbeBundle:
    return HardwareProbeBundle(
        robot=probe_robot(robot_backend, ip=robot_ip),
        camera=probe_camera(camera_backend, device_index=camera_device_index),
        robot_backend=robot_backend,
        camera_backend=camera_backend,
        robot_ip=robot_ip,
        camera_device_index=camera_device_index,
    )


def _disconnect_quietly(device: _Connectable | None) -> None:
    if device is None:
        return
    try:
        device.disconnect()
    except Exception:
        pass
