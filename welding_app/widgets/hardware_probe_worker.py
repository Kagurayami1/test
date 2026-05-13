"""Background connect for persistent JAKA + VSensor (keeps session open)."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, Signal

from welding_app.backend.hardware.app_runtime import persistent_connect_rceshi
from welding_app.backend.hardware.status_probe import HardwareProbeBundle


class HardwareProbeSignals(QObject):
    finished = Signal(object)  # HardwareProbeBundle


class PersistentHardwareConnectRunnable(QRunnable):
    """首次/重连：在后台线程建立常驻连接，避免阻塞 UI。"""

    def __init__(
        self,
        signals: HardwareProbeSignals,
        *,
        robot_ip: str,
        camera_device_index: int = 0,
    ) -> None:
        super().__init__()
        self._signals = signals
        self._robot_ip = robot_ip
        self._camera_device_index = camera_device_index
        self.setAutoDelete(True)

    def run(self) -> None:
        bundle = persistent_connect_rceshi(
            robot_ip=self._robot_ip,
            camera_device_index=self._camera_device_index,
        )
        self._signals.finished.emit(bundle)
