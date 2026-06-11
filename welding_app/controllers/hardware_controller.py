from __future__ import annotations

import math
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QThreadPool, QTimer, Qt, Signal

from welding_app.backend.hardware.app_runtime import (
    disconnect_persistent_camera,
    disconnect_persistent_robot,
    disconnect_persistent,
    get_persistent_camera,
    get_persistent_robot,
    peek_persistent_status,
    persistent_connect_camera,
    persistent_connect_robot,
)
from welding_app.backend.hardware.probe_control import periodic_hardware_probe_paused
from welding_app.backend.hardware.status_probe import HardwareProbeBundle
from welding_app.backend.simulation.tcp_sync.site_ik import jaka_tcp_vendor_axes_fix_mm_rad
from welding_app.controllers.real_robot_sync import TcpMirrorWarmup, WarmupResult
from welding_app.config import (
    CAPTURED_POINT_CLOUD_DIR,
    GLOBAL_CAMERA_CAPTURE_PCD,
    DEFAULT_HARDWARE_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
    DEFAULT_HARDWARE_ROBOT_BACKEND,
    DEFAULT_HARDWARE_ROBOT_IP,
)
from welding_app.view_models.system_status import SystemStatusItem, SystemStatusViewModel
from welding_app.widgets.camera_capture_worker import (
    CameraCaptureSignals,
    CameraPointCloudCaptureRunnable,
)
from welding_app.widgets.hardware_probe_worker import (
    HardwareProbeSignals,
    PersistentHardwareConnectRunnable,
)
from welding_app.widgets.robot_joint_path_worker import (
    RobotJointPathExecutionRunnable,
    RobotJointPathExecutionSignals,
)
from welding_app.widgets.log_panel import LogPanel
from welding_app.widgets.real_robot_tcp_poll_thread import RealRobotTcpPollThread
from welding_app.widgets.simulation_panel import SimulationPanel
from welding_app.widgets.status_monitor import StatusMonitor


JOINT_MIRROR_ALPHA = 0.35
JOINT_MIRROR_DEADBAND_RAD = 0.002
TCP_MIRROR_ALPHA = 0.30
TCP_MIRROR_POS_DEADBAND_MM = 0.20
TCP_MIRROR_ROT_DEADBAND_RAD = 0.002


class HardwareController(QObject):
    """Owns persistent hardware sessions and keeps related UI panels in sync."""

    tcp_mirror_warmup_cancelled = Signal()
    joint_mirror_state_changed = Signal(bool)
    device_status_changed = Signal(object)
    camera_capture_finished = Signal(bool, str, bool)
    robot_motion_log = Signal(str, str)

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
        self._joint_mirror_enabled = False
        self._auto_joint_mirror_attempted = False
        self._last_joint_zero_sdk_trace_log_monotonic = 0.0
        self._tcp_mirror_enabled = False
        self._tcp_warmup = TcpMirrorWarmup()
        self._tcp_warmup_timer: QTimer | None = None
        self._last_joint_rad: tuple[float, ...] | None = None
        self._filtered_joint_rad: tuple[float, ...] | None = None
        self._last_applied_joint_rad: tuple[float, ...] | None = None
        self._last_raw_tcp_pose_mm_deg: tuple[float, float, float, float, float, float] | None = None
        self._capture_tcp_pose_mm_deg: tuple[float, float, float, float, float, float] | None = None
        self._last_aligned_tcp_pose_mm_deg: tuple[float, float, float, float, float, float] | None = None
        self._filtered_tcp_pose_mm_rad: tuple[float, float, float, float, float, float] | None = None
        self._last_applied_tcp_pose_mm_rad: tuple[float, float, float, float, float, float] | None = None
        self._robot_motion_busy = False
        self._robot_motion_cancel: threading.Event | None = None
        self.robot_motion_log.connect(self._log_panel.append_log, Qt.ConnectionType.QueuedConnection)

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
        self._tcp_poll_thread.joints_rad.connect(
            self._on_real_robot_joints_rad,
            Qt.ConnectionType.QueuedConnection,
        )
        self._tcp_poll_thread.pose_mm_rad.connect(
            self._on_real_robot_tcp_pose_mm_rad,
            Qt.ConnectionType.QueuedConnection,
        )

        self._capture_busy = False
        self._camera_capture_signals = CameraCaptureSignals(self)
        self._camera_capture_signals.finished.connect(
            self._dispatch_camera_capture_result,
            Qt.ConnectionType.QueuedConnection,
        )
        self._robot_motion_signals = RobotJointPathExecutionSignals(self)
        self._robot_motion_signals.progress.connect(
            self._log_panel.append_log,
            Qt.ConnectionType.QueuedConnection,
        )
        self._robot_motion_signals.finished.connect(
            self._on_robot_motion_finished,
            Qt.ConnectionType.QueuedConnection,
        )

    def set_tcp_mirror_enabled(self, enabled: bool) -> None:
        """实机 TCP 经 IK 驱动仿真。开启时先短时关节镜像预同步，再切 TCP。"""
        if not enabled:
            self._stop_tcp_mirror_warmup(clear_joint_from_warmup=True)
            self._tcp_mirror_enabled = False
            self._filtered_tcp_pose_mm_rad = None
            self._last_applied_tcp_pose_mm_rad = None
            self._tcp_poll_thread.set_pose_rad_enabled(False)
            self._tcp_poll_thread.set_joint_poll_enabled(self._joint_mirror_enabled)
            self._simulation_panel.set_real_robot_tcp_mirror_enabled(False, log=True)
            return
        self._start_tcp_mirror_joint_warmup()

    def set_joint_mirror_enabled(self, enabled: bool) -> None:
        """实机关节角驱动仿真模型（需后端实现 :meth:`get_joint_positions_radians`）。"""
        changed = self._joint_mirror_enabled != bool(enabled)
        if enabled and self._tcp_warmup.active:
            self._stop_tcp_mirror_warmup(clear_joint_from_warmup=True)
            self.tcp_mirror_warmup_cancelled.emit()
        if enabled:
            self._tcp_mirror_enabled = False
            self._filtered_tcp_pose_mm_rad = None
            self._last_applied_tcp_pose_mm_rad = None
            self._simulation_panel.set_real_robot_tcp_mirror_enabled(False, log=True)
            self._tcp_poll_thread.set_pose_rad_enabled(False)
        self._joint_mirror_enabled = bool(enabled)
        if not self._joint_mirror_enabled:
            self._filtered_joint_rad = None
            self._last_applied_joint_rad = None
        self._tcp_poll_thread.set_joint_poll_enabled(self._joint_mirror_enabled)
        self._simulation_panel.set_real_robot_joint_mirror_enabled(self._joint_mirror_enabled, log=True)
        if changed:
            self.joint_mirror_state_changed.emit(self._joint_mirror_enabled)

    def start(self) -> None:
        QTimer.singleShot(900, self.enqueue_persistent_connect)
        self._health_timer.start()
        self._tcp_poll_thread.start()

    def shutdown(self) -> None:
        if self._robot_motion_busy:
            cancel = self._robot_motion_cancel
            if cancel is not None:
                cancel.set()
            robot = get_persistent_robot()
            if robot is not None and robot.is_connected():
                try:
                    robot.emergency_stop()
                except Exception:
                    pass
        self._health_timer.stop()
        self._stop_tcp_mirror_warmup(clear_joint_from_warmup=True)
        self._tcp_poll_thread.stop_and_wait()
        disconnect_persistent()

    def execute_joint_path_on_robot(self, joint_path: object) -> bool:
        if self._robot_motion_busy:
            self._log_panel.append_log("真实机器人正在执行路径，请先停止或等待完成。", "WARN")
            return False
        if not isinstance(joint_path, (tuple, list)) or len(joint_path) < 2:
            self._log_panel.append_log("暂无可执行的仿真路径，请先选中焊缝并点击“仿真运行”。", "WARN")
            return False
        robot = get_persistent_robot()
        if robot is None or not robot.is_connected():
            self._log_panel.append_log("机器人未连接，无法开始真实运动。", "WARN")
            self.refresh_device_status()
            return False

        self.set_joint_mirror_enabled(False)
        self.set_tcp_mirror_enabled(False)
        self._robot_motion_cancel = threading.Event()
        self._robot_motion_busy = True
        runnable = RobotJointPathExecutionRunnable(
            self._robot_motion_signals,
            joint_path,
            cancel_event=self._robot_motion_cancel,
        )
        self._log_panel.append_log(
            f"真实机器人开始执行仿真路径：{len(joint_path)} 个关节路径点。",
            "INFO",
        )
        QThreadPool.globalInstance().start(runnable)
        return True

    def emergency_stop_robot(self) -> None:
        cancel = self._robot_motion_cancel
        if cancel is not None:
            cancel.set()

        def _stop() -> None:
            robot = get_persistent_robot()
            if robot is None or not robot.is_connected():
                self.robot_motion_log.emit("急停请求：机器人未连接。", "WARN")
                return
            try:
                robot.emergency_stop()
                self.robot_motion_log.emit("急停请求已下发：已中断当前机器人运动。", "WARN")
            except Exception as exc:  # noqa: BLE001
                self.robot_motion_log.emit(f"急停请求下发失败：{exc}", "ERROR")

        threading.Thread(target=_stop, daemon=True).start()

    def _on_robot_motion_finished(self, ok: bool, message: str, executed: int) -> None:
        self._robot_motion_busy = False
        self._robot_motion_cancel = None
        level = "INFO" if ok else "WARN"
        self._log_panel.append_log(f"{message} 已下发 {executed} 个目标点。", level)
        self.refresh_device_status()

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
        self._last_raw_tcp_pose_mm_deg = (
            float(x_mm),
            float(y_mm),
            float(z_mm),
            float(rx_deg),
            float(ry_deg),
            float(rz_deg),
        )
        # 与 TCP→IK 路径一致：先轴对齐再显示，避免与「关节驱动的仿真 FK」心理预期不一致
        ax, ay, az, arx, ary, arz = jaka_tcp_vendor_axes_fix_mm_rad(
            x_mm,
            y_mm,
            z_mm,
            rx_deg * 0.017453292519943295,
            ry_deg * 0.017453292519943295,
            rz_deg * 0.017453292519943295,
        )
        self._last_aligned_tcp_pose_mm_deg = (
            ax,
            ay,
            az,
            arx * 57.29577951308232,
            ary * 57.29577951308232,
            arz * 57.29577951308232,
        )
        self._simulation_panel.tcp_telemetry_overlay.set_real_tcp_mm_deg(
            ax,
            ay,
            az,
            self._last_aligned_tcp_pose_mm_deg[3],
            self._last_aligned_tcp_pose_mm_deg[4],
            self._last_aligned_tcp_pose_mm_deg[5],
        )
        self._status_monitor.set_tcp_text(f"{ax:.3f}, {ay:.3f}, {az:.3f}")

    def last_aligned_tcp_pose_mm_deg(self) -> tuple[float, float, float, float, float, float] | None:
        return self._last_aligned_tcp_pose_mm_deg

    def last_raw_tcp_pose_mm_deg(self) -> tuple[float, float, float, float, float, float] | None:
        return self._last_raw_tcp_pose_mm_deg

    def capture_tcp_pose_mm_deg(self) -> tuple[float, float, float, float, float, float] | None:
        """TCP at the start of the last point-cloud capture (for hand-eye overlay)."""
        return self._capture_tcp_pose_mm_deg

    def _on_real_robot_tcp_pose_mm_rad(
        self,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        rx_rad: float,
        ry_rad: float,
        rz_rad: float,
    ) -> None:
        if not self._tcp_mirror_enabled:
            return
        filtered = self._filter_tcp_pose_mm_rad((x_mm, y_mm, z_mm, rx_rad, ry_rad, rz_rad))
        if filtered is None:
            return
        self._simulation_panel.apply_real_robot_tcp_pose_mm_rad(
            *filtered
        )

    def _on_real_robot_joints_rad(self, joints: object) -> None:
        if not isinstance(joints, (tuple, list)) or len(joints) == 0:
            return
        vals = tuple(float(x) for x in joints)
        self._last_joint_rad = vals
        now = time.monotonic()
        all_zero = all(abs(v) < 1e-9 for v in vals)
        if all_zero and now - self._last_joint_zero_sdk_trace_log_monotonic >= 5.0:
            self._last_joint_zero_sdk_trace_log_monotonic = now
            r = get_persistent_robot()
            tr = (getattr(r, "last_joint_sdk_trace", None) or "").strip()
            if tr:
                self._log_panel.append_log(
                    f"[关节同步诊断] 读取结果持续为 0，最近一次设备返回摘要：{tr}",
                    "WARN",
                )
            else:
                self._log_panel.append_log(
                    "[关节同步诊断] 读取结果持续为 0，请检查机器人连接和关节读数权限。",
                    "WARN",
                )
        if self._joint_mirror_enabled:
            filtered = self._filter_joint_mirror(vals)
            if filtered is not None:
                self._simulation_panel.apply_real_robot_joint_mirror(filtered)

    def _filter_joint_mirror(self, joints: tuple[float, ...]) -> tuple[float, ...] | None:
        if self._filtered_joint_rad is None or len(self._filtered_joint_rad) != len(joints):
            self._filtered_joint_rad = joints
            self._last_applied_joint_rad = joints
            return joints

        prev = self._filtered_joint_rad
        smoothed = tuple(
            prev[i] + JOINT_MIRROR_ALPHA * self._angular_delta(joints[i], prev[i])
            for i in range(len(joints))
        )
        self._filtered_joint_rad = smoothed

        last = self._last_applied_joint_rad
        if last is not None and len(last) == len(smoothed):
            max_delta = max(abs(self._angular_delta(smoothed[i], last[i])) for i in range(len(smoothed)))
            if max_delta < JOINT_MIRROR_DEADBAND_RAD:
                return None

        self._last_applied_joint_rad = smoothed
        return smoothed

    def _filter_tcp_pose_mm_rad(
        self,
        pose: tuple[float, float, float, float, float, float],
    ) -> tuple[float, float, float, float, float, float] | None:
        if self._filtered_tcp_pose_mm_rad is None:
            self._filtered_tcp_pose_mm_rad = pose
            self._last_applied_tcp_pose_mm_rad = pose
            return pose

        prev = self._filtered_tcp_pose_mm_rad
        smoothed = (
            prev[0] + TCP_MIRROR_ALPHA * (pose[0] - prev[0]),
            prev[1] + TCP_MIRROR_ALPHA * (pose[1] - prev[1]),
            prev[2] + TCP_MIRROR_ALPHA * (pose[2] - prev[2]),
            prev[3] + TCP_MIRROR_ALPHA * self._angular_delta(pose[3], prev[3]),
            prev[4] + TCP_MIRROR_ALPHA * self._angular_delta(pose[4], prev[4]),
            prev[5] + TCP_MIRROR_ALPHA * self._angular_delta(pose[5], prev[5]),
        )
        self._filtered_tcp_pose_mm_rad = smoothed

        last = self._last_applied_tcp_pose_mm_rad
        if last is not None:
            max_pos_delta = max(abs(smoothed[i] - last[i]) for i in range(3))
            max_rot_delta = max(abs(self._angular_delta(smoothed[i], last[i])) for i in range(3, 6))
            if (
                max_pos_delta < TCP_MIRROR_POS_DEADBAND_MM
                and max_rot_delta < TCP_MIRROR_ROT_DEADBAND_RAD
            ):
                return None

        self._last_applied_tcp_pose_mm_rad = smoothed
        return smoothed

    @staticmethod
    def _angular_delta(target: float, reference: float) -> float:
        return math.atan2(math.sin(target - reference), math.cos(target - reference))

    def _stop_tcp_mirror_warmup(self, *, clear_joint_from_warmup: bool) -> None:
        was = self._tcp_warmup.stop()
        if self._tcp_warmup_timer is not None:
            self._tcp_warmup_timer.stop()
            self._tcp_warmup_timer.deleteLater()
            self._tcp_warmup_timer = None
        if was and clear_joint_from_warmup and self._joint_mirror_enabled and not self._tcp_mirror_enabled:
            self._joint_mirror_enabled = False
            self._simulation_panel.set_real_robot_joint_mirror_enabled(False, log=False)
        self._tcp_poll_thread.set_joint_poll_enabled(self._joint_mirror_enabled)

    def _start_tcp_mirror_joint_warmup(self) -> None:
        self._stop_tcp_mirror_warmup(clear_joint_from_warmup=True)
        self._tcp_warmup.stop()
        self._tcp_mirror_enabled = True
        self._filtered_tcp_pose_mm_rad = None
        self._last_applied_tcp_pose_mm_rad = None
        self._tcp_poll_thread.set_pose_rad_enabled(True)
        self._simulation_panel.set_real_robot_tcp_mirror_enabled(True, log=True)
        self._joint_mirror_enabled = False
        self._filtered_joint_rad = None
        self._last_applied_joint_rad = None
        self._tcp_poll_thread.set_joint_poll_enabled(False)
        self._simulation_panel.set_real_robot_joint_mirror_enabled(False, log=False)
        self._log_panel.append_log(
            "TCP 同步：已启用实机 TCP 位姿驱动仿真。",
            "INFO",
        )

    def _tcp_warmup_tick(self) -> None:
        if not self._tcp_warmup.active:
            return
        result = self._tcp_warmup.tick(
            real_joints=self._last_joint_rad,
            sim_joints=self._simulation_panel.get_arm_joint_positions_radians(),
        )
        if result is WarmupResult.TIMEOUT:
            self._log_panel.append_log(
                "TCP 预同步：超时或尚未加载仿真模型，仍切换为 TCP 驱动。",
                "WARN",
            )
            self._finish_tcp_warmup_enable_tcp()
            return
        if result is WarmupResult.READY:
            self._log_panel.append_log("TCP 预同步：关节已对齐，切换为 TCP 驱动。", "INFO")
            self._finish_tcp_warmup_enable_tcp()

    def _finish_tcp_warmup_enable_tcp(self) -> None:
        if not self._tcp_warmup.active:
            return
        self._tcp_warmup.stop()
        if self._tcp_warmup_timer is not None:
            self._tcp_warmup_timer.stop()
            self._tcp_warmup_timer.deleteLater()
            self._tcp_warmup_timer = None
        self._joint_mirror_enabled = False
        self._tcp_poll_thread.set_joint_poll_enabled(False)
        self._simulation_panel.set_real_robot_joint_mirror_enabled(False, log=False)
        self._tcp_mirror_enabled = True
        self._tcp_poll_thread.set_pose_rad_enabled(True)
        self._simulation_panel.set_real_robot_tcp_mirror_enabled(True, log=True)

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
        self._emit_device_status(bundle)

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
        if bundle.robot.ok:
            self._auto_enable_joint_mirror_once()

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

    def _auto_enable_joint_mirror_once(self) -> None:
        """Startup convenience: enable joint mirror once when the robot session is ready."""
        if self._auto_joint_mirror_attempted:
            return
        self._auto_joint_mirror_attempted = True
        if self._joint_mirror_enabled or self._tcp_mirror_enabled:
            return
        self._log_panel.append_log("机器人已连接，自动开启实机关节同步到仿真。", "INFO")
        self.set_joint_mirror_enabled(True)

    def refresh_device_status(self) -> None:
        self._emit_device_status(peek_persistent_status())

    def connect_robot(self, ip: str) -> None:
        ip = ip.strip() or self._robot_ip
        outcome = persistent_connect_robot(robot_backend=self._robot_backend, robot_ip=ip)
        self._robot_ip = ip
        if outcome.ok:
            self._log_panel.append_log(f"设备管理：机器人连接成功，IP：{ip}", "INFO")
            self._auto_enable_joint_mirror_once()
        else:
            self._log_panel.append_log(f"设备管理：机器人连接失败：{outcome.detail}", "WARN")
        self._apply_hardware_bundle(peek_persistent_status())

    def disconnect_robot(self) -> None:
        self.set_joint_mirror_enabled(False)
        disconnect_persistent_robot()
        self._log_panel.append_log("设备管理：机器人已断开。", "INFO")
        self._apply_hardware_bundle(peek_persistent_status())

    def connect_camera(self, camera_backend: str | int, device_index: int | None = None) -> None:
        if device_index is None:
            backend = self._camera_backend
            idx = max(0, int(camera_backend))
        else:
            backend = str(camera_backend).strip() or self._camera_backend
            idx = max(0, int(device_index))
        self._camera_backend = backend
        outcome = persistent_connect_camera(
            camera_backend=backend,
            camera_device_index=idx,
        )
        self._camera_device_index = idx
        if outcome.ok:
            self._log_panel.append_log(f"设备管理：相机连接成功，{outcome.endpoint}", "INFO")
        else:
            self._log_panel.append_log(f"设备管理：相机连接失败：{outcome.detail}", "WARN")
        self._apply_hardware_bundle(peek_persistent_status())

    def disconnect_camera(self) -> None:
        disconnect_persistent_camera()
        self._log_panel.append_log("设备管理：相机已断开。", "INFO")
        self._apply_hardware_bundle(peek_persistent_status())

    def robot_power_on(self) -> None:
        self._call_robot_action("power_on", "机器人上电")

    def robot_power_off(self) -> None:
        self._call_robot_action("power_off", "机器人下电")

    def robot_enable(self) -> None:
        self._call_robot_action("enable_robot", "机器人使能")

    def robot_disable(self) -> None:
        self._call_robot_action("disable_robot", "机器人下使能")

    def apply_camera_parameters(self, values: object) -> None:
        camera = get_persistent_camera()
        if camera is None or not camera.is_connected():
            self._log_panel.append_log("设备管理：相机未连接，无法设置参数。", "WARN")
            self.refresh_device_status()
            return
        if not isinstance(values, dict):
            self._log_panel.append_log("设备管理：相机参数格式异常。", "WARN")
            return
        try:
            camera.set_parameter_values(values)
            self._log_panel.append_log("设备管理：相机参数已下发。", "INFO")
        except Exception as exc:  # noqa: BLE001
            self._log_panel.append_log(f"设备管理：相机参数下发失败：{exc}", "WARN")
        self.refresh_device_status()

    def run_camera_action(self, action_key: str) -> None:
        camera = get_persistent_camera()
        if camera is None or not camera.is_connected():
            self._log_panel.append_log("设备管理：相机未连接，无法执行动作。", "WARN")
            self.refresh_device_status()
            return
        try:
            actions = {spec.key: spec for spec in camera.action_specs()}
            label = actions.get(action_key).label if action_key in actions else str(action_key)
            camera.run_action(action_key)
            self._log_panel.append_log(f"设备管理：相机动作完成：{label}", "INFO")
        except Exception as exc:  # noqa: BLE001
            self._log_panel.append_log(f"设备管理：相机动作失败：{exc}", "WARN")
        self.refresh_device_status()

    def capture_busy(self) -> bool:
        return self._capture_busy

    def capture_point_cloud_to_default_dir(self, *, open_geometry_after: bool = False) -> bool:
        """Capture to ``runtime/captured_point_clouds/global_camera_capture.pcd`` (overwrite)."""
        if self._capture_busy:
            self._log_panel.append_log("相机：正在采集中，请稍候。", "WARN")
            return False
        camera = get_persistent_camera()
        if camera is None or not camera.is_connected():
            self._log_panel.append_log(
                "相机：未连接，无法拍照。请先在「设备管理」连接全局相机。",
                "WARN",
            )
            return False
        CAPTURED_POINT_CLOUD_DIR.mkdir(parents=True, exist_ok=True)
        out_path = GLOBAL_CAMERA_CAPTURE_PCD
        self._capture_tcp_pose_mm_deg = self._last_raw_tcp_pose_mm_deg
        self._capture_busy = True
        self._log_panel.append_log("相机：开始拍照采集。", "INFO")
        runnable = CameraPointCloudCaptureRunnable(
            self._camera_capture_signals,
            out_path,
            open_geometry_after=open_geometry_after,
        )
        QThreadPool.globalInstance().start(runnable)
        return True

    def _dispatch_camera_capture_result(self, ok: bool, message: str, open_geometry_after: bool) -> None:
        self._capture_busy = False
        if ok:
            self._log_panel.append_log("相机：采集完成。", "INFO")
            self.camera_capture_finished.emit(True, message, open_geometry_after)
        else:
            self._log_panel.append_log(f"相机：采集失败 — {message}", "WARN")
            self.camera_capture_finished.emit(False, message, open_geometry_after)

    def _call_robot_action(self, method_name: str, label: str) -> None:
        robot = get_persistent_robot()
        if robot is None or not robot.is_connected():
            self._log_panel.append_log(f"设备管理：机器人未连接，无法{label}。", "WARN")
            self.refresh_device_status()
            return
        try:
            getattr(robot, method_name)()
            self._log_panel.append_log(f"设备管理：{label}完成。", "INFO")
        except Exception as exc:  # noqa: BLE001
            self._log_panel.append_log(f"设备管理：{label}失败：{exc}", "WARN")
        self.refresh_device_status()

    def _emit_device_status(self, bundle: HardwareProbeBundle) -> None:
        robot = get_persistent_robot()
        camera = get_persistent_camera()
        robot_fields = {}
        camera_fields = {}
        camera_specs = ()
        camera_values = {}
        camera_actions = ()
        if robot is not None:
            try:
                robot_fields = dict(robot.status_fields())
            except Exception as exc:  # noqa: BLE001
                robot_fields = {"status_error": str(exc)}
        if camera is not None:
            try:
                camera_fields = dict(camera.status_fields())
            except Exception as exc:  # noqa: BLE001
                camera_fields = {"status_error": str(exc)}
            try:
                camera_specs = tuple(camera.parameter_specs())
                camera_values = dict(camera.get_parameter_values())
                camera_actions = tuple(camera.action_specs())
            except Exception as exc:  # noqa: BLE001
                camera_fields["parameter_error"] = str(exc)
        self.device_status_changed.emit(
            {
                "robot": bundle.robot,
                "camera": bundle.camera,
                "robot_ip": bundle.robot_ip or self._robot_ip,
                "camera_device_index": bundle.camera_device_index,
                "robot_backend": bundle.robot_backend or self._robot_backend,
                "camera_backend": bundle.camera_backend or self._camera_backend,
                "robot_fields": robot_fields,
                "camera_fields": camera_fields,
                "camera_parameter_specs": camera_specs,
                "camera_parameter_values": camera_values,
                "camera_action_specs": camera_actions,
            }
        )

    @staticmethod
    def _system_status_from_probe(bundle: HardwareProbeBundle) -> SystemStatusViewModel:
        bus_ok = bundle.bus_ok
        robot_ok = bundle.robot.ok
        camera_ok = bundle.camera.ok
        return SystemStatusViewModel(
            items=(
                SystemStatusItem(
                    "bus",
                    "设备连接",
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
                    "相机",
                    "正常" if camera_ok else "异常",
                    "ok" if camera_ok else "error",
                    bundle.camera.detail,
                ),
                SystemStatusItem("welder", "焊机", "未接入", "error"),
                SystemStatusItem("local_cam", "局部相机", "未接入", "error"),
                SystemStatusItem("torch_clean", "清枪装置", "未接入", "error"),
                SystemStatusItem("shutter", "气动保护盖", "—", "muted"),
            )
        )
