"""Background QThread polling real robot TCP for simulation overlay (non-blocking UI)."""

from __future__ import annotations

import math
import threading

from PySide6.QtCore import QThread, Signal

from welding_app.backend.hardware.app_runtime import get_persistent_robot
from welding_app.backend.hardware.probe_control import periodic_hardware_probe_paused


class RealRobotTcpPollThread(QThread):
    """轮询 ``get_tcp_pose``：``pose_mm_deg`` 为 UI（mm+度）；``pose_mm_rad`` 为 IK（mm+弧度）。"""

    pose_mm_deg = Signal(float, float, float, float, float, float)
    pose_mm_rad = Signal(float, float, float, float, float, float)
    joints_rad = Signal(object)

    def __init__(self, *, interval_ms: int = 50, parent: object | None = None) -> None:
        super().__init__(parent)
        self._stop = False
        self._interval_ms = max(20, interval_ms)
        self._lock = threading.Lock()
        self._poll_joint_positions = False
        self._emit_pose_rad = True

    def set_joint_poll_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._poll_joint_positions = bool(enabled)

    def set_pose_rad_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._emit_pose_rad = bool(enabled)

    def stop_and_wait(self, timeout_ms: int = 3000) -> None:
        self._stop = True
        self.wait(timeout_ms)

    def run(self) -> None:
        while not self._stop:
            self.msleep(self._interval_ms)
            if periodic_hardware_probe_paused():
                continue
            robot = get_persistent_robot()
            if robot is None or not robot.is_connected():
                continue
            with self._lock:
                poll_joint_positions = self._poll_joint_positions
                emit_pose_rad = self._emit_pose_rad
            try:
                p = robot.get_tcp_pose()
                self.pose_mm_deg.emit(
                    float(p.x),
                    float(p.y),
                    float(p.z),
                    math.degrees(float(p.rx)),
                    math.degrees(float(p.ry)),
                    math.degrees(float(p.rz)),
                )
                if emit_pose_rad:
                    self.pose_mm_rad.emit(
                        float(p.x),
                        float(p.y),
                        float(p.z),
                        float(p.rx),
                        float(p.ry),
                        float(p.rz),
                    )
            except Exception:
                pass
            if not poll_joint_positions:
                continue
            try:
                joints = robot.get_joint_positions_radians()
                if joints is not None:
                    self.joints_rad.emit(tuple(float(x) for x in joints))
            except Exception:
                pass
