from __future__ import annotations

from pathlib import Path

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

from welding_app.backend.vision.point_cloud_overlay import format_overlay_log_message
from welding_app.config import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_HANDEYE_MATRIX_PATH,
    GLOBAL_CAMERA_CAPTURE_PCD,
    POINT_CLOUD_OVERLAY_CONFIG_PATH,
    SIMULATION_POINT_CLOUD_MAX_POINTS,
    SIMULATION_POINT_CLOUD_READ_MAX,
)
from welding_app.widgets.point_cloud_overlay_worker import (
    PointCloudOverlayRunnable,
    PointCloudOverlaySignals,
)
from welding_app.controllers.hardware_controller import HardwareController
from welding_app.pages import (
    ParameterSettingsPage,
    ProductionReportPage,
    WorkpieceManagerPage,
)
from welding_app.views.geometry_view import GeometryView
from welding_app.views.simulation_view import SimulationView
from welding_app.widgets.bottom_monitor_panel import BottomMonitorPanel
from welding_app.widgets.device_management_page import DeviceManagementPage
from welding_app.widgets.execution_control_panel import ExecutionControlPanel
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
        self.device_page = DeviceManagementPage()
        self.execution_panel = ExecutionControlPanel()
        self.log_panel = LogPanel()
        self.status_monitor = StatusMonitor()
        self.bottom_monitor = BottomMonitorPanel(self.log_panel)

        self.pages = QStackedWidget()
        self.page_map: dict[str, QWidget] = {}

        self.hardware_controller = HardwareController(
            simulation_panel=self.simulation_panel,
            status_monitor=self.status_monitor,
            log_panel=self.log_panel,
            parent=self,
        )
        self._overlay_signals = PointCloudOverlaySignals()
        self._overlay_signals.finished.connect(self._on_point_cloud_overlay_finished)
        self._point_cloud_overlay_busy = False

        self._build_layout()
        self._build_status_bar()
        self._connect_signals()

        self.statusBar().showMessage("系统就绪")
        self.log_panel.append_log(f"{APP_NAME}启动完成")
        self.log_panel.append_log("正在接入默认 UR5e 机器人仿真模型")
        QTimer.singleShot(300, self._load_default_robot)
        self.hardware_controller.start()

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
            "devices": self.device_page,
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
        self.execution_panel.jointMirrorToSimChanged.connect(
            self.hardware_controller.set_joint_mirror_enabled
        )
        self.execution_panel.tcpMirrorToSimChanged.connect(
            self.hardware_controller.set_tcp_mirror_enabled
        )
        self.execution_panel.simJointMoveDegRequested.connect(
            self.sim_view.apply_simulation_joint_targets_degrees
        )
        self.execution_panel.cameraCaptureRequested.connect(
            self._on_camera_capture_requested
        )
        self.execution_panel.openPointCloudViewRequested.connect(
            self._on_open_point_cloud_view
        )
        self.execution_panel.clearSimulationPointCloudRequested.connect(
            self.sim_view.clear_camera_point_cloud_overlay
        )
        self.hardware_controller.camera_capture_finished.connect(
            self._on_camera_capture_finished
        )
        self.hardware_controller.device_status_changed.connect(
            self._on_device_status_for_execution_panel
        )

        self.sim_view.logMessage.connect(self.log_panel.append_log)
        self.geometry_view.logMessage.connect(self.log_panel.append_log)
        self.workpiece_geometry_view.logMessage.connect(self.log_panel.append_log)
        self.sim_view.modelLoaded.connect(self._on_model_loaded)
        self.sim_view.realRobotMirrorDisabledForSimTest.connect(
            self._on_real_robot_mirror_cleared_for_sim_test
        )
        self.sim_view.realRobotTcpMirrorDisabledForSimTest.connect(
            self._on_real_robot_tcp_mirror_cleared_for_sim_test
        )
        self.hardware_controller.tcp_mirror_warmup_cancelled.connect(
            self._on_tcp_mirror_warmup_cancelled
        )
        self.hardware_controller.joint_mirror_state_changed.connect(
            self._reflect_joint_mirror_state
        )
        self.hardware_controller.device_status_changed.connect(
            self.device_page.apply_device_status
        )
        self.device_page.robotConnectRequested.connect(self.hardware_controller.connect_robot)
        self.device_page.robotDisconnectRequested.connect(self.hardware_controller.disconnect_robot)
        self.device_page.cameraConnectRequested.connect(self.hardware_controller.connect_camera)
        self.device_page.cameraDisconnectRequested.connect(self.hardware_controller.disconnect_camera)
        self.device_page.robotPowerOnRequested.connect(self.hardware_controller.robot_power_on)
        self.device_page.robotPowerOffRequested.connect(self.hardware_controller.robot_power_off)
        self.device_page.robotEnableRequested.connect(self.hardware_controller.robot_enable)
        self.device_page.robotDisableRequested.connect(self.hardware_controller.robot_disable)
        self.device_page.cameraParametersApplyRequested.connect(
            self.hardware_controller.apply_camera_parameters
        )
        self.device_page.refreshRequested.connect(self.hardware_controller.refresh_device_status)
        self.sim_view.simulationPauseStateChanged.connect(
            self.execution_panel.reflect_simulation_paused
        )

    def _reflect_joint_mirror_state(self, enabled: bool) -> None:
        self.execution_panel.joint_mirror_check.blockSignals(True)
        self.execution_panel.joint_mirror_check.setChecked(enabled)
        self.execution_panel.joint_mirror_check.blockSignals(False)
        if enabled:
            self.execution_panel.tcp_mirror_check.blockSignals(True)
            self.execution_panel.tcp_mirror_check.setChecked(False)
            self.execution_panel.tcp_mirror_check.blockSignals(False)

    def _on_real_robot_mirror_cleared_for_sim_test(self) -> None:
        self.execution_panel.joint_mirror_check.blockSignals(True)
        self.execution_panel.joint_mirror_check.setChecked(False)
        self.execution_panel.joint_mirror_check.blockSignals(False)
        self.hardware_controller.set_joint_mirror_enabled(False)

    def _on_real_robot_tcp_mirror_cleared_for_sim_test(self) -> None:
        self.execution_panel.tcp_mirror_check.blockSignals(True)
        self.execution_panel.tcp_mirror_check.setChecked(False)
        self.execution_panel.tcp_mirror_check.blockSignals(False)
        self.hardware_controller.set_tcp_mirror_enabled(False)

    def _on_tcp_mirror_warmup_cancelled(self) -> None:
        """关节同步抢占了 TCP 预同步（例如 API 侧打开关节镜像）时，取消 TCP 勾选。"""
        self.execution_panel.tcp_mirror_check.blockSignals(True)
        self.execution_panel.tcp_mirror_check.setChecked(False)
        self.execution_panel.tcp_mirror_check.blockSignals(False)

    def _switch_page(self, page_key: str) -> None:
        page = self.page_map.get(page_key)
        if page is None:
            return
        self.pages.setCurrentWidget(page)
        self.top_nav.set_active_page(page_key)
        page_name = {
            "execution": "任务执行",
            "workpiece": "工件管理",
            "devices": "设备管理",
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

    def _on_open_point_cloud_view(self) -> None:
        self.simulation_panel.show_geometry()
        if not GLOBAL_CAMERA_CAPTURE_PCD.is_file():
            self.log_panel.append_log(
                "点云视图：尚未保存点云，请先使用「拍照并保存点云」。",
                "WARN",
            )
            return
        self.geometry_view.load_point_cloud(GLOBAL_CAMERA_CAPTURE_PCD)
        self.simulation_panel.set_scene_status("点云已加载")
        self.status_monitor.set_program("点云检查")

    def _on_camera_capture_requested(self, open_geometry_after: bool) -> None:
        if self.hardware_controller.capture_busy():
            return
        self.execution_panel.set_camera_capture_busy(True)
        started = self.hardware_controller.capture_point_cloud_to_default_dir(
            open_geometry_after=open_geometry_after,
        )
        if not started:
            self.execution_panel.set_camera_capture_busy(False)

    def _on_camera_capture_finished(self, ok: bool, message: str, open_geometry_after: bool) -> None:
        self.execution_panel.set_camera_capture_busy(False)
        if not ok:
            QMessageBox.warning(self, "点云采集", message)
            return
        if open_geometry_after:
            self.simulation_panel.show_geometry()
            self.geometry_view.load_point_cloud(message)
            self.simulation_panel.set_scene_status("点云已加载")
            self.status_monitor.set_program("点云检查")
        if self.execution_panel.simulation_point_cloud_overlay_enabled():
            self._overlay_camera_point_cloud_in_simulation(message)
        self.execution_panel.set_status("点云已保存")

    def _overlay_camera_point_cloud_in_simulation(self, pcd_path: str) -> None:
        if self._point_cloud_overlay_busy:
            self.log_panel.append_log("相机点云叠加：上一次转换尚未完成，请稍候。", "WARN")
            return
        pose = self.hardware_controller.capture_tcp_pose_mm_deg()
        if pose is None:
            pose = self.hardware_controller.last_raw_tcp_pose_mm_deg()
        if pose is None:
            self.log_panel.append_log(
                "相机点云叠加：尚未收到机器人 TCP 位姿，无法转换到仿真坐标系。",
                "WARN",
            )
            return

        self._point_cloud_overlay_busy = True
        self.simulation_panel.set_scene_status("点云转换中…")
        self.execution_panel.set_status("点云转换中…")
        runnable = PointCloudOverlayRunnable(
            self._overlay_signals,
            pcd_path=Path(pcd_path),
            robot_tcp_xyzrpy_mm_deg=pose,
            handeye_path=DEFAULT_HANDEYE_MATRIX_PATH,
            overlay_config_path=POINT_CLOUD_OVERLAY_CONFIG_PATH,
            max_points=SIMULATION_POINT_CLOUD_MAX_POINTS,
            read_max_points=SIMULATION_POINT_CLOUD_READ_MAX,
        )
        QThreadPool.globalInstance().start(runnable)

    def _on_point_cloud_overlay_finished(self, ok: bool, result: object, message: str) -> None:
        self._point_cloud_overlay_busy = False
        if not ok or result is None:
            self.log_panel.append_log(f"相机点云叠加：坐标转换失败：{message}", "WARN")
            self.simulation_panel.set_scene_status("点云叠加失败")
            self.execution_panel.set_status("点云叠加失败")
            return

        self.sim_view.set_camera_point_cloud_overlay(result.points_m, result.colors)
        self.simulation_panel.show_simulation()
        gl = self.sim_view.gl_widget
        drawn = int(getattr(gl, "_last_point_cloud_drawn", 0)) if gl is not None else 0
        self.simulation_panel.set_scene_status(f"点云叠加 {drawn}/{result.point_count} 点")
        self.status_monitor.set_program("点云叠加")
        msg, level = format_overlay_log_message(result, drawn=drawn)
        self.log_panel.append_log(msg, level)
        self.execution_panel.set_status("点云已叠加")

    def _on_device_status_for_execution_panel(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        camera = payload.get("camera")
        connected = bool(getattr(camera, "ok", False))
        self.execution_panel.set_camera_connected(connected)

    def _on_model_loaded(self, model_key: str) -> None:
        self.execution_panel.set_status("仿真就绪")
        self.simulation_panel.set_robot_loaded(model_key)
        self.status_monitor.set_robot(model_key)
        self.statusBar().showMessage("系统就绪")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self.hardware_controller.shutdown()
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
