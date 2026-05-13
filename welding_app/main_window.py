from __future__ import annotations

from PySide6.QtCore import QRect, Qt, QThreadPool, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from welding_app.backend.hardware.app_runtime import disconnect_persistent, peek_persistent_status
from welding_app.backend.hardware.probe_control import periodic_hardware_probe_paused
from welding_app.backend.hardware.status_probe import HardwareProbeBundle
from welding_app.config import APP_NAME, APP_VERSION, DEFAULT_HARDWARE_ROBOT_IP
from welding_app.pages import (
    ParameterSettingsPage,
    ProductionReportPage,
    WorkpieceManagerPage,
)
from welding_app.views.geometry_view import GeometryView
from welding_app.views.simulation_view import SimulationView
from welding_app.widgets.bottom_monitor_panel import BottomMonitorPanel
from welding_app.widgets.execution_control_panel import ExecutionControlPanel
from welding_app.widgets.hardware_probe_worker import HardwareProbeSignals, PersistentHardwareConnectRunnable
from welding_app.widgets.real_robot_tcp_poll_thread import RealRobotTcpPollThread
from welding_app.widgets.log_panel import LogPanel
from welding_app.widgets.simulation_panel import SimulationPanel
from welding_app.widgets.status_monitor import StatusMonitor
from welding_app.widgets.task_execution_page import TaskExecutionPage
from welding_app.widgets.top_navigation_bar import TopNavigationBar
from welding_app.widgets.user_info_dialog import UserInfoDialog
from welding_app.widgets.weld_task_panel import WeldTaskPanel


class WeldingMainWindow(QMainWindow):
    NORMAL_WIDTH_RATIO = 0.78
    NORMAL_HEIGHT_RATIO = 0.78
    NORMAL_MAX_WIDTH = 1280
    NORMAL_MAX_HEIGHT = 760

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1180, 720)
        self._normal_geometry: QRect | None = None
        self._is_app_maximized = False

        self.top_nav = TopNavigationBar(version=APP_VERSION)
        self.task_panel = WeldTaskPanel()
        self.sim_view = SimulationView()
        self.geometry_view = GeometryView()
        self.workpiece_geometry_view = GeometryView()
        self.simulation_panel = SimulationPanel(self.sim_view, self.geometry_view)
        self.execution_panel = ExecutionControlPanel()
        self.log_panel = LogPanel()
        self.status_monitor = StatusMonitor()
        self.bottom_monitor = BottomMonitorPanel(self.log_panel)

        self.pages = QStackedWidget()
        self.page_map: dict[str, QWidget] = {}

        self._hardware_robot_ip = DEFAULT_HARDWARE_ROBOT_IP
        self._hardware_io_busy = False
        self._last_logged_robot_ok: bool | None = None
        self._last_logged_camera_ok: bool | None = None
        self._probe_signals = HardwareProbeSignals(self)
        self._probe_signals.finished.connect(
            self._on_persistent_connect_finished,
            Qt.ConnectionType.QueuedConnection,
        )
        self._hw_health_timer = QTimer(self)
        self._hw_health_timer.setInterval(8000)
        self._hw_health_timer.timeout.connect(self._tick_hardware_health)

        self._build_layout()
        self._build_status_bar()
        self._connect_signals()

        self.statusBar().showMessage("系统就绪")
        self.log_panel.append_log(f"{APP_NAME}启动完成")
        self.log_panel.append_log("正在接入默认 UR5e 机器人仿真模型")
        QTimer.singleShot(300, self._load_default_robot)
        QTimer.singleShot(900, self._enqueue_persistent_connect)
        self._hw_health_timer.start()

        self._tcp_poll_thread = RealRobotTcpPollThread(interval_ms=50, parent=self)
        self._tcp_poll_thread.pose_mm_deg.connect(
            self._on_real_robot_tcp_pose,
            Qt.ConnectionType.QueuedConnection,
        )
        self._tcp_poll_thread.start()

    def _build_layout(self) -> None:
        root = QWidget()
        root.setObjectName("pageShell")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.top_nav)
        layout.addWidget(self.pages, stretch=1)
        self.setCentralWidget(root)

        self.page_map = {
            "execution": TaskExecutionPage(
                self.task_panel,
                self.simulation_panel,
                self.execution_panel,
                self.bottom_monitor,
            ),
            "workpiece": WorkpieceManagerPage(self.workpiece_geometry_view),
            "reports": ProductionReportPage(),
            "settings": ParameterSettingsPage(),
        }
        for page in self.page_map.values():
            self.pages.addWidget(page)
        self._switch_page("execution")

    def _build_status_bar(self) -> None:
        meta = QFrame()
        meta.setObjectName("statusBarMeta")
        layout = QHBoxLayout(meta)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(14)

        software_state = QLabel("软件状态：运行中")
        software_state.setObjectName("bottomStatusOnline")
        version = QLabel(f"版本号：{APP_VERSION}")
        version.setObjectName("bottomStatusMeta")
        layout.addWidget(software_state)
        layout.addWidget(version)

        self.statusBar().addPermanentWidget(meta)

    def _connect_signals(self) -> None:
        self.top_nav.pageChanged.connect(self._switch_page)
        self.top_nav.userInfoRequested.connect(self._show_user_info)
        self.top_nav.minimizeRequested.connect(self.showMinimized)
        self.top_nav.maximizeRequested.connect(self._toggle_maximized)
        self.top_nav.closeRequested.connect(self.close)
        self.task_panel.taskSelected.connect(self._on_task_selected)

        self.execution_panel.loadRobotRequested.connect(self.sim_view.load_model)
        self.execution_panel.resetRequested.connect(self.sim_view.reset_simulation)
        self.execution_panel.pauseRequested.connect(self.sim_view.set_paused)
        self.execution_panel.simulateRequested.connect(self._run_simulation_preview)

        self.sim_view.logMessage.connect(self.log_panel.append_log)
        self.geometry_view.logMessage.connect(self.log_panel.append_log)
        self.workpiece_geometry_view.logMessage.connect(self.log_panel.append_log)
        self.sim_view.modelLoaded.connect(self._on_model_loaded)

    def _on_real_robot_tcp_pose(
        self,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        rx_deg: float,
        ry_deg: float,
        rz_deg: float,
    ) -> None:
        self.simulation_panel.tcp_telemetry_overlay.set_real_tcp_mm_deg(
            x_mm, y_mm, z_mm, rx_deg, ry_deg, rz_deg
        )
        self.status_monitor.set_tcp_text(f"{x_mm:.3f}, {y_mm:.3f}, {z_mm:.3f}")

    def _switch_page(self, page_key: str) -> None:
        page = self.page_map.get(page_key)
        if page is None:
            return
        self.pages.setCurrentWidget(page)
        self.top_nav.set_active_page(page_key)
        page_name = {
            "execution": "任务执行",
            "workpiece": "工件管理",
            "reports": "生产报表",
            "settings": "参数设置",
        }.get(page_key, page_key)
        self.statusBar().showMessage(f"当前页面：{page_name}")

    def _show_user_info(self) -> None:
        dialog = UserInfoDialog(self)
        dialog.exec()

    def is_app_maximized(self) -> bool:
        return self._is_app_maximized

    def show_app_maximized(self) -> None:
        self._set_app_maximized(True)

    def _toggle_maximized(self) -> None:
        self._set_app_maximized(not self._is_app_maximized)

    def _set_app_maximized(self, maximized: bool) -> None:
        if self._is_app_maximized and not maximized:
            self.setGeometry(self._normal_window_geometry())
        elif not self._is_app_maximized and maximized:
            self._normal_geometry = self.geometry()
            self.setGeometry(self._maximized_window_geometry())

        self.setWindowState(Qt.WindowState.WindowNoState)
        self._is_app_maximized = maximized
        self.top_nav.set_maximized(maximized)

    def _maximized_window_geometry(self) -> QRect:
        screen = self.screen()
        if screen is None:
            return self.geometry()
        return screen.availableGeometry()

    def _normal_window_geometry(self) -> QRect:
        screen = self.screen()
        if screen is None:
            return self._normal_geometry or self.geometry()

        available = screen.availableGeometry()
        width = min(
            self.NORMAL_MAX_WIDTH,
            max(self.minimumWidth(), int(available.width() * self.NORMAL_WIDTH_RATIO)),
        )
        height = min(
            self.NORMAL_MAX_HEIGHT,
            max(self.minimumHeight(), int(available.height() * self.NORMAL_HEIGHT_RATIO)),
        )
        x = available.x() + (available.width() - width) // 2
        y = available.y() + (available.height() - height) // 2
        self._normal_geometry = QRect(x, y, width, height)
        return self._normal_geometry

    def _load_default_robot(self) -> None:
        if self.sim_view.current_model_key is not None:
            return
        self.simulation_panel.set_scene_status("加载中")
        self.sim_view.load_model("jaka_A5")

    def _on_task_selected(self, task_name: str) -> None:
        self.log_panel.append_log(f"选中焊缝任务：{task_name}")
        self.simulation_panel.set_scene_status(f"{task_name} 待执行")
        self.execution_panel.set_status(f"已选择 {task_name}")

    def _on_model_loaded(self, model_key: str) -> None:
        self.execution_panel.set_status("仿真就绪")
        self.simulation_panel.set_robot_loaded(model_key)
        self.status_monitor.set_robot(model_key)
        self.statusBar().showMessage("系统就绪")

    def _enqueue_persistent_connect(self) -> None:
        """后台建立常驻连接（login + 相机打开），与业务共用同一会话。"""
        if periodic_hardware_probe_paused():
            return
        if self._hardware_io_busy:
            return
        self._hardware_io_busy = True
        self.status_monitor.set_peripheral_sdk_summary("连接外设中…", ok=None)
        runnable = PersistentHardwareConnectRunnable(
            self._probe_signals,
            robot_ip=self._hardware_robot_ip,
        )
        QThreadPool.globalInstance().start(runnable)

    def _on_persistent_connect_finished(self, bundle: object) -> None:
        self._hardware_io_busy = False
        if not isinstance(bundle, HardwareProbeBundle):
            return
        self._apply_hardware_bundle(bundle)

    def _tick_hardware_health(self) -> None:
        """轻量心跳：读 TCP / 会话标志，不断开连接。"""
        if periodic_hardware_probe_paused():
            return
        if self._hardware_io_busy:
            return
        self._apply_hardware_bundle(peek_persistent_status())

    def _apply_hardware_bundle(self, bundle: HardwareProbeBundle) -> None:
        self.simulation_panel.apply_hardware_probe(bundle)

        target_ip = bundle.robot_ip or self._hardware_robot_ip
        robot_changed = (
            self._last_logged_robot_ok is None or self._last_logged_robot_ok != bundle.robot.ok
        )
        camera_changed = (
            self._last_logged_camera_ok is None or self._last_logged_camera_ok != bundle.camera.ok
        )

        if robot_changed:
            if bundle.robot.ok:
                ip_show = bundle.robot.endpoint or target_ip
                self.log_panel.append_log(
                    f"机器人 SDK 常驻连接成功，保持登录 IP：{ip_show}",
                    "INFO",
                )
            else:
                self.log_panel.append_log(
                    f"机器人 SDK 异常/不可用（配置 IP {target_ip}）：{bundle.robot.detail}",
                    "WARN",
                )
            self._last_logged_robot_ok = bundle.robot.ok

        if camera_changed:
            if bundle.camera.ok:
                dev = bundle.camera.endpoint or f"索引 {bundle.camera_device_index}"
                self.log_panel.append_log(
                    f"全局相机 SDK 常驻连接成功，设备：{dev}（device_index={bundle.camera_device_index}）",
                    "INFO",
                )
            else:
                self.log_panel.append_log(
                    f"全局相机 SDK 异常/未连接（device_index={bundle.camera_device_index}）：{bundle.camera.detail}",
                    "WARN",
                )
            self._last_logged_camera_ok = bundle.camera.ok

        if bundle.bus_ok:
            self.status_monitor.set_peripheral_sdk_summary("正常（机器人+相机）", ok=True)
        else:
            bad: list[str] = []
            if not bundle.robot.ok:
                bad.append("机器人")
            if not bundle.camera.ok:
                bad.append("相机")
            self.status_monitor.set_peripheral_sdk_summary(f"异常（{'、'.join(bad)}）", ok=False)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if hasattr(self, "_tcp_poll_thread"):
            self._tcp_poll_thread.stop_and_wait()
        disconnect_persistent()
        super().closeEvent(event)

    def _run_simulation_preview(self) -> None:
        self.sim_view.run_weld_preview()
        self.simulation_panel.show_simulation()
        self.simulation_panel.set_scene_status("轨迹仿真")
        self.status_monitor.set_program("轨迹仿真")

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "关于",
            f"{APP_NAME}\n"
            "集成 MuJoCo 机器人仿真、点云/STL 显示和 TCP 轨迹可视化。",
        )

    def _load_point_cloud(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入点云",
            "",
            "Point Cloud (*.pcd);;All Files (*.*)",
        )
        if not path:
            return
        self.simulation_panel.show_geometry()
        self.geometry_view.load_point_cloud(path)
        self.simulation_panel.set_scene_status("点云已加载")
        self.status_monitor.set_program("点云检查")

    def _load_stl_model(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入 STL 模型",
            "",
            "STL Model (*.stl);;All Files (*.*)",
        )
        if not path:
            return
        self.simulation_panel.show_geometry()
        self.geometry_view.load_stl(path)
        self.simulation_panel.set_scene_status("STL 已加载")
        self.status_monitor.set_program("模型检查")

    def _show_tcp_trajectory(self) -> None:
        points = self.sim_view.tcp_trajectory_points()
        self.simulation_panel.show_geometry()
        self.geometry_view.show_tcp_trajectory(points)
        self.simulation_panel.set_scene_status(f"TCP 轨迹 {len(points)} 点")
        self.status_monitor.set_program("轨迹预览")
        if len(points):
            p = points[-1]
            self.status_monitor.set_tcp_text(f"{p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f}")
