from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot


class TelemetryBridge(QObject):
    """Read-only telemetry snapshot for overlays and the status bar."""

    telemetryChanged = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._tcp = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        self._current = 0.0
        self._voltage = 0.0
        self._current_state = "仿真就绪"
        self._robot_status = "仿真就绪"
        self._welder_status = "未接入"
        self._global_camera_status = "未连接"
        self._local_camera_status = "未接入"
        self._torch_cleaner_status = "未接入"
        self._gas_pressure_status = "关闭"

    @Property(str, notify=telemetryChanged)
    def tcpText(self) -> str:
        x, y, z, rx, ry, rz = self._tcp
        return f"TCP X: {x:.3f} Y: {y:.3f} Z: {z:.3f} Rx: {rx:.2f} Ry: {ry:.2f} Rz: {rz:.2f}"

    @Property(str, notify=telemetryChanged)
    def electricText(self) -> str:
        return f"电流: {self._current:.0f} A | 电压: {self._voltage:.1f} V"

    @Property(str, notify=telemetryChanged)
    def currentStatusText(self) -> str:
        return f"当前状态: {self._current_state}"

    @Property(str, notify=telemetryChanged)
    def robotStatus(self) -> str:
        return self._robot_status

    @Property(str, notify=telemetryChanged)
    def welderStatus(self) -> str:
        return self._welder_status

    @Property(str, notify=telemetryChanged)
    def globalCameraStatus(self) -> str:
        return self._global_camera_status

    @Property(str, notify=telemetryChanged)
    def localCameraStatus(self) -> str:
        return self._local_camera_status

    @Property(str, notify=telemetryChanged)
    def torchCleanerStatus(self) -> str:
        return self._torch_cleaner_status

    @Property(str, notify=telemetryChanged)
    def gasPressureStatus(self) -> str:
        return self._gas_pressure_status

    @Slot(float, float, float, float, float, float)
    def updateTcpPose(self, x: float, y: float, z: float, rx: float, ry: float, rz: float) -> None:
        self._tcp = (x, y, z, rx, ry, rz)
        self.telemetryChanged.emit()

    @Slot(float, float)
    def updateElectric(self, current: float, voltage: float) -> None:
        self._current = max(0.0, current)
        self._voltage = max(0.0, voltage)
        self.telemetryChanged.emit()

    @Slot(str, str, str, str, str, str, str)
    def updateStatuses(
        self,
        robot: str,
        welder: str,
        global_camera: str,
        local_camera: str,
        torch_cleaner: str,
        gas_pressure: str,
        current_state: str,
    ) -> None:
        self._robot_status = robot
        self._welder_status = welder
        self._global_camera_status = global_camera
        self._local_camera_status = local_camera
        self._torch_cleaner_status = torch_cleaner
        self._gas_pressure_status = gas_pressure
        self._current_state = current_state
        self.telemetryChanged.emit()
