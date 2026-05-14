from __future__ import annotations

from PySide6.QtCore import QObject, QThreadPool, QTimer, Qt

from welding_app.backend.hardware.app_runtime import disconnect_persistent, peek_persistent_status
from welding_app.backend.hardware.probe_control import periodic_hardware_probe_paused
from welding_app.backend.hardware.status_probe import HardwareProbeBundle
from welding_app.config import (
    DEFAULT_HARDWARE_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
    DEFAULT_HARDWARE_ROBOT_BACKEND,
    DEFAULT_HARDWARE_ROBOT_IP,
)
from welding_app.view_models.system_status import SystemStatusItem, SystemStatusViewModel
from welding_app.widgets.hardware_probe_worker import (
    HardwareProbeSignals,
    PersistentHardwareConnectRunnable,
)
from welding_app.widgets.log_panel import LogPanel
from welding_app.widgets.real_robot_tcp_poll_thread import RealRobotTcpPollThread
from welding_app.widgets.simulation_panel import SimulationPanel
from welding_app.widgets.status_monitor import StatusMonitor


class HardwareController(QObject):
    """Owns persistent hardware sessions and keeps related UI panels in sync."""

    def __init__(
        self,
        *,
        simulation_panel: SimulationPanel,
        status_monitor: StatusMonitor,
        log_panel: LogPanel,
        robot_backend: str = DEFAULT_HARDWARE_ROBOT_BACKEND,
        camera_backend: str = DEFAULT_HARDWARE_CAMERA_BACKEND,
        robot_ip: str = DEFAULT_HARDWARE_ROBOT_IP,
        camera_device_index: int = DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._simulation_panel = simulation_panel
        self._status_monitor = status_monitor
        self._log_panel = log_panel
        self._robot_backend = robot_backend
        self._camera_backend = camera_backend
        self._robot_ip = robot_ip
        self._camera_device_index = camera_device_index
        self._hardware_io_busy = False
        self._last_logged_robot_ok: bool | None = None
        self._last_logged_camera_ok: bool | None = None

        self._probe_signals = HardwareProbeSignals(self)
        self._probe_signals.finished.connect(
            self._on_persistent_connect_finished,
            Qt.ConnectionType.QueuedConnection,
        )

        self._health_timer = QTimer(self)
        self._health_timer.setInterval(8000)
        self._health_timer.timeout.connect(self._tick_hardware_health)

        self._tcp_poll_thread = RealRobotTcpPollThread(interval_ms=50, parent=self)
        self._tcp_poll_thread.pose_mm_deg.connect(
            self._on_real_robot_tcp_pose,
            Qt.ConnectionType.QueuedConnection,
        )

    def start(self) -> None:
        QTimer.singleShot(900, self.enqueue_persistent_connect)
        self._health_timer.start()
        self._tcp_poll_thread.start()

    def shutdown(self) -> None:
        self._health_timer.stop()
        self._tcp_poll_thread.stop_and_wait()
        disconnect_persistent()

    def enqueue_persistent_connect(self) -> None:
        """Build a shared robot/camera SDK session on a worker thread."""
        if periodic_hardware_probe_paused():
            return
        if self._hardware_io_busy:
            return
        self._hardware_io_busy = True
        self._status_monitor.set_peripheral_summary("连接外设中…", ok=None)
        runnable = PersistentHardwareConnectRunnable(
            self._probe_signals,
            robot_backend=self._robot_backend,
            camera_backend=self._camera_backend,
            robot_ip=self._robot_ip,
            camera_device_index=self._camera_device_index,
        )
        QThreadPool.globalInstance().start(runnable)

    def _on_real_robot_tcp_pose(
        self,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        rx_deg: float,
        ry_deg: float,
        rz_deg: float,
    ) -> None:
        self._simulation_panel.tcp_telemetry_overlay.set_real_tcp_mm_deg(
            x_mm, y_mm, z_mm, rx_deg, ry_deg, rz_deg
        )
        self._status_monitor.set_tcp_text(f"{x_mm:.3f}, {y_mm:.3f}, {z_mm:.3f}")

    def _on_persistent_connect_finished(self, bundle: object) -> None:
        self._hardware_io_busy = False
        if isinstance(bundle, HardwareProbeBundle):
            self._apply_hardware_bundle(bundle)

    def _tick_hardware_health(self) -> None:
        """Lightweight heartbeat: infer status without reconnecting SDK sessions."""
        if periodic_hardware_probe_paused():
            return
        if self._hardware_io_busy:
            return
        self._apply_hardware_bundle(peek_persistent_status())

    def _apply_hardware_bundle(self, bundle: HardwareProbeBundle) -> None:
        self._simulation_panel.apply_system_status(self._system_status_from_probe(bundle))

        target_ip = bundle.robot_ip or self._robot_ip
        robot_changed = (
            self._last_logged_robot_ok is None
            or self._last_logged_robot_ok != bundle.robot.ok
        )
        camera_changed = (
            self._last_logged_camera_ok is None
            or self._last_logged_camera_ok != bundle.camera.ok
        )

        if robot_changed:
            if bundle.robot.ok:
                ip_show = bundle.robot.endpoint or target_ip
                self._log_panel.append_log(
                    f"机器人后端常驻连接成功，保持登录 IP：{ip_show}",
                    "INFO",
                )
            else:
                self._log_panel.append_log(
                    f"机器人后端异常/不可用（配置 IP {target_ip}）：{bundle.robot.detail}",
                    "WARN",
                )
            self._last_logged_robot_ok = bundle.robot.ok

        if camera_changed:
            if bundle.camera.ok:
                dev = bundle.camera.endpoint or f"索引 {bundle.camera_device_index}"
                self._log_panel.append_log(
                    f"全局相机后端常驻连接成功，设备：{dev}（device_index={bundle.camera_device_index}）",
                    "INFO",
                )
            else:
                self._log_panel.append_log(
                    f"全局相机后端异常/未连接（device_index={bundle.camera_device_index}）：{bundle.camera.detail}",
                    "WARN",
                )
            self._last_logged_camera_ok = bundle.camera.ok

        if bundle.bus_ok:
            self._status_monitor.set_peripheral_summary("正常（机器人+相机）", ok=True)
            return

        bad: list[str] = []
        if not bundle.robot.ok:
            bad.append("机器人")
        if not bundle.camera.ok:
            bad.append("相机")
        self._status_monitor.set_peripheral_summary(f"异常（{'、'.join(bad)}）", ok=False)

    @staticmethod
    def _system_status_from_probe(bundle: HardwareProbeBundle) -> SystemStatusViewModel:
        bus_ok = bundle.bus_ok
        robot_ok = bundle.robot.ok
        camera_ok = bundle.camera.ok
        return SystemStatusViewModel(
            items=(
                SystemStatusItem(
                    "bus",
                    "设备链路",
                    "正常" if bus_ok else "异常",
                    "ok" if bus_ok else "error",
                ),
                SystemStatusItem(
                    "robot",
                    "机器人",
                    "正常" if robot_ok else "异常",
                    "ok" if robot_ok else "error",
                    bundle.robot.detail,
                ),
                SystemStatusItem(
                    "camera",
                    "全局相机",
                    "正常" if camera_ok else "异常",
                    "ok" if camera_ok else "error",
                    bundle.camera.detail,
                ),
                SystemStatusItem("welder", "焊机", "未接入", "warn"),
                SystemStatusItem("local_cam", "局部相机", "未接入", "warn"),
                SystemStatusItem("torch_clean", "清枪装置", "未接入", "warn"),
                SystemStatusItem("shutter", "气动保护盖", "—", "warn"),
            )
        )
