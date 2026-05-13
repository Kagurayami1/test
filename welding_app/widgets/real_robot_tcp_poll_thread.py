"""Background QThread polling real robot TCP for simulation overlay (non-blocking UI)."""

from __future__ import annotations

import math

from PySide6.QtCore import QThread, Signal

from welding_app.backend.hardware.app_runtime import get_persistent_robot
from welding_app.backend.hardware.probe_control import periodic_hardware_probe_paused


class RealRobotTcpPollThread(QThread):
    """Periodic :meth:`get_tcp_pose` on a worker thread; emit SI units for UI (mm + deg)."""

    pose_mm_deg = Signal(float, float, float, float, float, float)

    def __init__(self, *, interval_ms: int = 50, parent: object | None = None) -> None:
        super().__init__(parent)
        self._stop = False
        self._interval_ms = max(20, interval_ms)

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
            except Exception:
                pass
