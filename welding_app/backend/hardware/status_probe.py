"""Synchronous probe for rceshi robot / VSensor camera (short connect/disconnect)."""

from __future__ import annotations

from dataclasses import dataclass

from .factories import create_camera, create_robot


@dataclass(frozen=True, slots=True)
class ProbeOutcome:
    ok: bool
    detail: str
    # 成功时：机器人填 IP；相机填「名称@地址」等；失败时为空
    endpoint: str = ""


def probe_rceshi_robot(ip: str) -> ProbeOutcome:
    """Try ``login`` then ``logout`` on default JAKA backend."""
    try:
        robot = create_robot("rceshi_jaka", ip=ip)
        robot.connect()
        try:
            robot.disconnect()
        except Exception:
            pass
        return ProbeOutcome(True, "", endpoint=ip)
    except Exception as exc:  # noqa: BLE001
        return ProbeOutcome(False, str(exc).strip() or type(exc).__name__)


def probe_rceshi_camera(*, device_index: int = 0) -> ProbeOutcome:
    """Try camera discovery + connect + ``DeviceUnInit``."""
    try:
        cam = create_camera("rceshi_vsensor", device_index=device_index)
        cam.connect()
        endpoint = str(getattr(cam, "last_connected_endpoint", "") or "").strip()
        if not endpoint:
            endpoint = f"设备索引 {device_index}"
        try:
            cam.disconnect()
        except Exception:
            pass
        return ProbeOutcome(True, "", endpoint=endpoint)
    except Exception as exc:  # noqa: BLE001
        return ProbeOutcome(False, str(exc).strip() or type(exc).__name__)


@dataclass(frozen=True, slots=True)
class HardwareProbeBundle:
    robot: ProbeOutcome
    camera: ProbeOutcome
    robot_ip: str = ""
    camera_device_index: int = 0

    @property
    def bus_ok(self) -> bool:
        return self.robot.ok and self.camera.ok


def probe_rceshi_bundle(*, robot_ip: str, camera_device_index: int = 0) -> HardwareProbeBundle:
    return HardwareProbeBundle(
        robot=probe_rceshi_robot(robot_ip),
        camera=probe_rceshi_camera(device_index=camera_device_index),
        robot_ip=robot_ip,
        camera_device_index=camera_device_index,
    )
