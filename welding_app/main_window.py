from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QRect, Qt, QThreadPool, QTimer
from PySide6.QtGui import QCloseEvent, QIcon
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
from welding_app.io.workpiece_pose_result import (
    LoadedWorkpiecePoseResult,
    load_workpiece_pose_result,
    resolve_pose_result_to_robot_base,
)
from welding_app.backend.simulation.workpiece_weld_overlay import (
    weld_lines_by_id_for_pose_result,
    weld_pose_guide_catalog_for_pose_result,
)
from welding_app.backend.simulation.weld_preview_pose_source import (
    iter_weld_preview_pose_attempts,
)
from welding_app.config import (
    APP_LOGO_PATH,
    APP_NAME,
    APP_VERSION,
    DEFAULT_HANDEYE_MATRIX_PATH,
    DEFAULT_SIM_MODEL_KEY,
    GLOBAL_CAMERA_CAPTURE_PCD,
    POINT_CLOUD_OVERLAY_CONFIG_PATH,
    SIMULATION_POINT_CLOUD_MAX_POINTS,
    SIMULATION_POINT_CLOUD_READ_MAX,
    WELD_TORCH_TANGENT_AXIS,
    WELD_TRAVEL_ANGLE_DEG,
    WORKPIECE_POSES_DIR,
)
from welding_app.widgets.point_cloud_overlay_worker import (
    PointCloudOverlayRunnable,
    PointCloudOverlaySignals,
)
from welding_app.controllers.hardware_controller import HardwareController
from welding_app.pages import ProductionReportPage
from welding_app.widgets.parameter_settings_page import ParameterSettingsPage
from welding_app.views.geometry_view import GeometryView
from welding_app.views.simulation_view import SimulationView
from welding_app.widgets.workpiece_manager_page import WorkpieceManagerPage
from welding_app.widgets.bottom_monitor_panel import BottomMonitorPanel
from welding_app.widgets.device_management_page import DeviceManagementPage
from welding_app.widgets.execution_control_panel import ExecutionControlPanel
from welding_app.widgets.log_panel import LogPanel
from welding_app.widgets.simulation_panel import SimulationPanel
from welding_app.widgets.status_monitor import StatusMonitor
from welding_app.widgets.task_execution_page import TaskExecutionPage
from welding_app.widgets.top_navigation_bar import TopNavigationBar
from welding_app.widgets.user_info_dialog import UserInfoDialog
from welding_app.widgets.icon_utils import app_logo_pixmap
from welding_app.widgets.weld_task_panel import WeldTaskPanel
from welding_app.services.registered_workpiece_weld_tasks import weld_tasks_for_registered_workpiece
from welding_app.io.welds_catalog import load_welds_for_workpiece


class WeldingMainWindow(QMainWindow):
    NORMAL_WIDTH_RATIO = 0.78
    NORMAL_HEIGHT_RATIO = 0.78
    NORMAL_MAX_WIDTH = 1280
    NORMAL_MAX_HEIGHT = 760
    _LAZY_PAGE_KEYS = ("workpiece", "devices", "reports", "settings")

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowTitle(APP_NAME)
        logo_pix = app_logo_pixmap(APP_LOGO_PATH, 32)
        if not logo_pix.isNull():
            self.setWindowIcon(QIcon(logo_pix))
        self.setMinimumSize(1180, 720)
        self._normal_geometry: QRect | None = None
        self._is_app_maximized = False
        self._startup_robot_scheduled = False

        self.top_nav = TopNavigationBar(version=APP_VERSION)
        self.task_panel = WeldTaskPanel()
        self.sim_view = SimulationView()
        self.geometry_view = GeometryView()
        self.simulation_panel = SimulationPanel(self.sim_view, self.geometry_view)
        self.execution_panel = ExecutionControlPanel()
        self._device_page: DeviceManagementPage | None = None
        self._page_widgets: dict[str, QWidget] = {}
        self._page_stub_indices: dict[str, int] = {}
        self._device_page_signals_connected = False
        self._workpiece_page_signals_connected = False
        self._registered_weld_lines_by_id: dict[str, object] = {}
        self._registered_weld_display_lines_by_id: dict[str, object] = {}
        self._registered_weld_pose_guides_by_id: dict[str, object] = {}
        self._registered_weld_pose_skip_reasons_by_id: dict[str, str] = {}
        self.log_panel = LogPanel()
        self.status_monitor = StatusMonitor()
        self.bottom_monitor = BottomMonitorPanel(self.log_panel)

        self.pages = QStackedWidget()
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
        self.log_panel.append_log("正在接入默认 JAKA A5 机器人仿真模型")
        QTimer.singleShot(800, self.hardware_controller.start)

    def _build_layout(self) -> None:
        root = QWidget()
        root.setObjectName("pageShell")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.top_nav)
        layout.addWidget(self.pages, stretch=1)
        self.setCentralWidget(root)

        self.execution_page = TaskExecutionPage(
            self.task_panel,
            self.simulation_panel,
            self.execution_panel,
            self.bottom_monitor,
        )
        self._page_widgets["execution"] = self.execution_page
        self.pages.addWidget(self.execution_page)

        for page_key in self._LAZY_PAGE_KEYS:
            stub = QWidget()
            stub.setObjectName("pageLoadStub")
            self._page_stub_indices[page_key] = self.pages.count()
            self.pages.addWidget(stub)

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
        self.task_panel.checkedWeldsChanged.connect(
            self._on_weld_task_checks_changed
        )

        self.execution_panel.loadRobotRequested.connect(self.sim_view.load_model)
        self.execution_panel.startTaskRequested.connect(self._start_real_task_execution)
        self.execution_panel.emergencyStopRequested.connect(self.hardware_controller.emergency_stop_robot)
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
        self.simulation_panel.loadRegisteredWorkpieceRequested.connect(
            self._load_registered_workpiece_pose
        )
        self.simulation_panel.clearRegisteredWorkpieceRequested.connect(
            self._clear_registered_workpiece_pose
        )
        self.hardware_controller.camera_capture_finished.connect(
            self._on_camera_capture_finished
        )
        self.hardware_controller.device_status_changed.connect(
            self._on_device_status_for_execution_panel
        )

        self.sim_view.logMessage.connect(self.log_panel.append_log)
        self.geometry_view.logMessage.connect(self.log_panel.append_log)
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

    @property
    def page_map(self) -> dict[str, QWidget]:
        """已创建页面（含懒加载页，访问前需先 _ensure_page）。"""
        return self._page_widgets

    @property
    def device_page(self) -> DeviceManagementPage:
        page = self._ensure_page("devices")
        assert isinstance(page, DeviceManagementPage)
        return page

    def _ensure_page(self, page_key: str) -> QWidget:
        cached = self._page_widgets.get(page_key)
        if cached is not None:
            return cached

        if page_key == "workpiece":
            page: QWidget = WorkpieceManagerPage()
            self._connect_workpiece_page_signals(page)
        elif page_key == "devices":
            self._device_page = DeviceManagementPage()
            page = self._device_page
            self._connect_device_page_signals()
        elif page_key == "reports":
            page = ProductionReportPage()
        elif page_key == "settings":
            page = ParameterSettingsPage()
        else:
            raise KeyError(f"未知页面：{page_key}")

        self._page_widgets[page_key] = page
        stub_index = self._page_stub_indices.pop(page_key, None)
        if stub_index is not None:
            stub = self.pages.widget(stub_index)
            if stub is not None:
                self.pages.removeWidget(stub)
                stub.deleteLater()
            self.pages.insertWidget(stub_index, page)
        else:
            self.pages.addWidget(page)
        return page

    def _connect_workpiece_page_signals(self, page: WorkpieceManagerPage) -> None:
        if self._workpiece_page_signals_connected:
            return
        page.detail_geometry_view.logMessage.connect(self.log_panel.append_log)
        self._workpiece_page_signals_connected = True

    def _connect_device_page_signals(self) -> None:
        if self._device_page_signals_connected or self._device_page is None:
            return
        device = self._device_page
        self.hardware_controller.device_status_changed.connect(device.apply_device_status)
        device.robotConnectRequested.connect(self.hardware_controller.connect_robot)
        device.robotDisconnectRequested.connect(self.hardware_controller.disconnect_robot)
        device.cameraConnectRequested.connect(self.hardware_controller.connect_camera)
        device.cameraDisconnectRequested.connect(self.hardware_controller.disconnect_camera)
        device.robotPowerOnRequested.connect(self.hardware_controller.robot_power_on)
        device.robotPowerOffRequested.connect(self.hardware_controller.robot_power_off)
        device.robotEnableRequested.connect(self.hardware_controller.robot_enable)
        device.robotDisableRequested.connect(self.hardware_controller.robot_disable)
        device.cameraParametersApplyRequested.connect(
            self.hardware_controller.apply_camera_parameters
        )
        device.cameraActionRequested.connect(self.hardware_controller.run_camera_action)
        device.refreshRequested.connect(self.hardware_controller.refresh_device_status)
        self._device_page_signals_connected = True
        self.hardware_controller.refresh_device_status()

    def _switch_page(self, page_key: str) -> None:
        if page_key != "execution" and page_key not in self._LAZY_PAGE_KEYS:
            return
        page = self._ensure_page(page_key) if page_key != "execution" else self._page_widgets["execution"]
        self.pages.setCurrentWidget(page)
        self.simulation_panel.set_execution_page_active(page_key == "execution")
        self.top_nav.set_active_page(page_key)
        if page_key == "workpiece" and isinstance(page, WorkpieceManagerPage):
            QTimer.singleShot(0, page.on_page_activated)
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

    def prepare_first_show(self) -> None:
        """首次 show() 前设置全屏几何，避免先出现小窗再放大（双窗闪一下）。"""
        self._set_app_maximized(True, reset_window_state=False)

    def showEvent(self, event: QEvent) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._startup_robot_scheduled:
            self._startup_robot_scheduled = True
            # 主窗完成首帧后再加载 MuJoCo，避免与 show() 争抢合成出「第二个全屏窗」
            QTimer.singleShot(50, self._load_default_robot)

    def show_app_maximized(self) -> None:
        self._set_app_maximized(True)

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.simulation_panel.set_window_active(not self.isMinimized())

    def _toggle_maximized(self) -> None:
        self._set_app_maximized(not self._is_app_maximized)

    def _set_app_maximized(self, maximized: bool, *, reset_window_state: bool = True) -> None:
        if self._is_app_maximized and not maximized:
            self.setGeometry(self._normal_window_geometry())
        elif not self._is_app_maximized and maximized:
            if self._normal_geometry is None:
                self._normal_geometry = self._normal_window_geometry()
            self.setGeometry(self._maximized_window_geometry())

        # 首次 show 前勿 reset WindowState，否则 Windows 会先弹出默认尺寸再关闭重绘
        if reset_window_state and self.isVisible():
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
        self.sim_view.load_model(DEFAULT_SIM_MODEL_KEY)

    def _on_task_selected(self, task_name: str) -> None:
        self.log_panel.append_log(f"选中焊缝任务：{task_name}")
        self.simulation_panel.set_scene_status(f"{task_name} 待执行")
        self.execution_panel.set_status(f"已选择 {task_name}")

    def _on_open_point_cloud_view(self) -> None:
        self.simulation_panel.show_geometry()
        if not GLOBAL_CAMERA_CAPTURE_PCD.is_file():
            self.log_panel.append_log(
                "采集结果：暂无数据，请先拍照保存。",
                "WARN",
            )
            return
        self.geometry_view.load_point_cloud(GLOBAL_CAMERA_CAPTURE_PCD)
        self.simulation_panel.set_scene_status("采集结果已加载")
        self.status_monitor.set_program("结果查看")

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
            QMessageBox.warning(self, "拍照采集", message)
            return
        if open_geometry_after:
            self.simulation_panel.show_geometry()
            self.geometry_view.load_point_cloud(message)
            self.simulation_panel.set_scene_status("采集结果已加载")
            self.status_monitor.set_program("结果查看")
        if self.execution_panel.simulation_point_cloud_overlay_enabled():
            self._overlay_camera_point_cloud_in_simulation(message)
        self.execution_panel.set_status("采集完成")

    def _overlay_camera_point_cloud_in_simulation(self, pcd_path: str) -> None:
        if self._point_cloud_overlay_busy:
            self.log_panel.append_log("采集结果叠加：上一次处理尚未完成，请稍候。", "WARN")
            return
        pose = self.hardware_controller.capture_tcp_pose_mm_deg()
        if pose is None:
            pose = self.hardware_controller.last_raw_tcp_pose_mm_deg()
        if pose is None:
            self.log_panel.append_log(
                "采集结果叠加：尚未收到机器人位置，无法叠加到仿真画面。",
                "WARN",
            )
            return

        self._point_cloud_overlay_busy = True
        self.simulation_panel.set_scene_status("采集结果处理中…")
        self.execution_panel.set_status("采集结果处理中…")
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
            self.log_panel.append_log(f"采集结果叠加失败：{message}", "WARN")
            self.simulation_panel.set_scene_status("叠加失败")
            self.execution_panel.set_status("叠加失败")
            return

        self.sim_view.set_camera_point_cloud_overlay(result.points_m, result.colors)
        self.simulation_panel.show_simulation()
        gl = self.sim_view.gl_widget
        drawn = int(getattr(gl, "_last_point_cloud_drawn", 0)) if gl is not None else 0
        self.simulation_panel.set_scene_status("采集结果已叠加")
        self.status_monitor.set_program("结果叠加")
        msg, level = format_overlay_log_message(result, drawn=drawn)
        if drawn == 0 and getattr(result, "point_count", 0) > 0:
            msg, level = "采集结果已叠加到仿真画面，等待首帧绘制。", "INFO"
        self.log_panel.append_log(msg, level)
        QTimer.singleShot(250, self._log_sim_point_cloud_render_state)
        self.execution_panel.set_status("采集结果已叠加")

    def _log_sim_point_cloud_render_state(self) -> None:
        gl = self.sim_view.gl_widget
        renderer = getattr(gl, "_pc_gl", None) if gl is not None else None
        if renderer is None:
            return
        mode = str(getattr(renderer, "last_render_mode", "unknown"))
        err = str(getattr(renderer, "last_render_error", ""))
        total = int(getattr(gl, "_last_point_cloud_total", 0))
        drawn = int(getattr(gl, "_last_point_cloud_drawn", 0))
        if err:
            self.log_panel.append_log(
                f"仿真点云渲染：mode={mode}, drawn={drawn}/{total}, error={err}",
                "WARN",
            )
        else:
            self.log_panel.append_log(
                f"仿真点云渲染：mode={mode}, drawn={drawn}/{total}",
                "INFO",
            )

    def _on_device_status_for_execution_panel(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        camera = payload.get("camera")
        connected = bool(getattr(camera, "ok", False))
        self.execution_panel.set_camera_connected(connected)

    def _on_model_loaded(self, model_key: str) -> None:
        combo_idx = self.execution_panel.robot_combo.findText(model_key)
        if combo_idx >= 0:
            self.execution_panel.robot_combo.setCurrentIndex(combo_idx)
        self.execution_panel.set_status("仿真就绪")
        self.simulation_panel.set_robot_loaded(model_key)
        self.status_monitor.set_robot(model_key)
        self.statusBar().showMessage("系统就绪")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self.hardware_controller.shutdown()
        super().closeEvent(event)

    def _start_real_task_execution(self) -> None:
        joint_path = self.sim_view.current_planned_joint_path()
        if not joint_path:
            self.log_panel.append_log(
                "开始任务已取消：没有可执行的仿真路径，请先选中焊缝并点击“仿真运行”。",
                "WARN",
            )
            self.execution_panel.set_status("等待仿真路径")
            return
        if self.hardware_controller.execute_joint_path_on_robot(joint_path):
            self.execution_panel.set_status("真实机器人执行中")

    def _run_simulation_preview(self) -> None:
        seam_ids = self.task_panel.checked_seam_ids()
        if not seam_ids:
            self.log_panel.append_log("未选中焊缝任务，仿真运行已取消。", "WARN")
            self.simulation_panel.set_scene_status("等待选择焊缝")
            return
        seam_id = seam_ids[0]
        line = self._registered_weld_lines_by_id.get(seam_id)
        if line is None:
            self.log_panel.append_log(f"选中焊缝 {seam_id} 尚未加载到仿真坐标，无法运行。", "WARN")
            self.simulation_panel.set_scene_status("焊缝未加载")
            return
        if len(seam_ids) > 1:
            self.log_panel.append_log(f"已选择 {len(seam_ids)} 条焊缝，最小版先运行第一条：{seam_id}", "INFO")

        attempts = list(
            iter_weld_preview_pose_attempts(
                line_m=line,
                sidecar_pose_guide=self._registered_weld_pose_guides_by_id.get(seam_id),
                point_cloud_m=self.sim_view.current_camera_point_cloud_points_m(),
                tangent_axis=WELD_TORCH_TANGENT_AXIS,
                travel_angle_deg=WELD_TRAVEL_ANGLE_DEG,
            )
        )
        if not attempts:
            pose_skip_reason = self._registered_weld_pose_skip_reasons_by_id.get(seam_id)
            reason = pose_skip_reason or "缺少可用焊接姿态。"
            self.log_panel.append_log(
                f"焊缝 {seam_id} 焊接姿态无效，已停止仿真：{reason}",
                "WARN",
            )
            self.simulation_panel.set_scene_status("焊接姿态无效")
            return

        failure_messages: list[str] = []
        for attempt in attempts:
            if attempt.warning:
                self.log_panel.append_log(f"焊缝 {seam_id} {attempt.warning}", "WARN")
            if attempt.pose_guide is None:
                failure_messages.append(f"{attempt.source}: {attempt.error}")
                continue
            if attempt.source == "point-cloud-roi":
                self.log_panel.append_log(
                    f"焊缝 {seam_id} 使用当前点云 ROI 拟合两面并生成焊接姿态。",
                    "INFO",
                )
            elif failure_messages:
                self.log_panel.append_log(
                    f"焊缝 {seam_id} 点云姿态规划失败，正在回退到焊缝文件姿态。",
                    "WARN",
                )
            if self.sim_view.run_weld_line_preview(line, attempt.pose_guide):
                break
            failure_messages.append(f"{attempt.source}: 规划失败")
        else:
            self.log_panel.append_log(
                f"焊缝 {seam_id} 所有姿态候选均规划失败：{'; '.join(failure_messages)}",
                "WARN",
            )
            self.simulation_panel.set_scene_status("焊缝仿真失败")
            return

        self.simulation_panel.show_simulation()
        self.simulation_panel.set_scene_status("焊缝轨迹仿真")
        self.status_monitor.set_program("焊缝轨迹仿真")

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "关于",
            f"{APP_NAME}\n"
            "集成机器人仿真、工件显示、拍照采集和轨迹预览。",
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
        self.simulation_panel.set_scene_status("采集结果已加载")
        self.status_monitor.set_program("结果查看")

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
        self.simulation_panel.set_scene_status("工件模型已加载")
        self.status_monitor.set_program("模型检查")

    def _load_registered_workpiece_pose(self) -> None:
        WORKPIECE_POSES_DIR.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择配准工件结果 JSON",
            str(WORKPIECE_POSES_DIR),
            "JSON (*.json);;All Files (*.*)",
        )
        if not path:
            return
        try:
            loaded = load_workpiece_pose_result(Path(path))
            capture_tcp = self._resolve_workpiece_capture_tcp(loaded)
            result = resolve_pose_result_to_robot_base(
                loaded,
                handeye_path=DEFAULT_HANDEYE_MATRIX_PATH,
                capture_tcp_xyzrpy_mm_deg=capture_tcp,
                overlay_config_path=POINT_CLOUD_OVERLAY_CONFIG_PATH,
            )
        except Exception as exc:
            QMessageBox.critical(self, "加载配准工件失败", str(exc))
            self.log_panel.append_log(f"加载配准工件失败：{exc}", "ERROR")
            return

        if loaded.frame == "camera" and loaded.capture_tcp_xyzrpy_mm_deg is None:
            self.log_panel.append_log(
                "配准 JSON 未含采集 TCP，已使用当前/最近一次采集 TCP 做手眼转换。",
                "WARN",
            )

        self.sim_view.set_registered_workpiece_pose_result(result)
        self._load_registered_workpiece_weld_tasks(result)
        self.simulation_panel.show_simulation()
        self.simulation_panel.set_scene_status("配准工件已加载")
        self.status_monitor.set_program("配准工件")

    def _load_registered_workpiece_weld_tasks(
        self,
        pose_result: LoadedWorkpiecePoseResult,
    ) -> None:
        stl_path = pose_result.stl_path
        tasks = weld_tasks_for_registered_workpiece(stl_path)
        seams = load_welds_for_workpiece(stl_path) or []
        self._registered_weld_lines_by_id = weld_lines_by_id_for_pose_result(
            pose_result,
            seams,
            visibility_offset_distance_m=0.0,
        )
        self._registered_weld_display_lines_by_id = weld_lines_by_id_for_pose_result(
            pose_result,
            seams,
        )
        guides, skipped = weld_pose_guide_catalog_for_pose_result(
            pose_result,
            seams,
            tangent_axis=WELD_TORCH_TANGENT_AXIS,
            travel_angle_deg=WELD_TRAVEL_ANGLE_DEG,
        )
        self._registered_weld_pose_guides_by_id = guides
        self._registered_weld_pose_skip_reasons_by_id = skipped
        for weld_id, reason in skipped.items():
            self.log_panel.append_log(
                f"焊缝 {weld_id} 焊接姿态不可用：{reason}",
                "WARN",
            )
        if not tasks:
            self.task_panel.set_tasks([])
            self.sim_view.clear_weld_line_overlay(log=False)
            self.log_panel.append_log(
                f"未找到配准工件焊缝文件：{stl_path.with_suffix('.welds.json').name}",
                "WARN",
            )
            return
        self.task_panel.set_tasks(tasks)
        self.execution_page.expand_task_panel()
        self._refresh_registered_weld_overlay()
        self.log_panel.append_log(f"已加载配准工件焊缝任务：{len(tasks)} 条", "INFO")

    def _on_weld_task_checks_changed(self, _seam_ids: object) -> None:
        self._refresh_registered_weld_overlay()

    def _refresh_registered_weld_overlay(self) -> None:
        if not self._registered_weld_display_lines_by_id:
            self.sim_view.clear_weld_line_overlay(log=False)
            return
        selected = set(self.task_panel.checked_seam_ids())
        lines = [
            line
            for seam_id, line in self._registered_weld_display_lines_by_id.items()
            if seam_id in selected
        ]
        self.sim_view.set_weld_line_overlay(lines, log=False)

    def _resolve_workpiece_capture_tcp(
        self,
        result,
    ) -> tuple[float, float, float, float, float, float] | None:
        if result.capture_tcp_xyzrpy_mm_deg is not None:
            return result.capture_tcp_xyzrpy_mm_deg
        if result.frame != "camera":
            return None
        pose = self.hardware_controller.capture_tcp_pose_mm_deg()
        if pose is None:
            pose = self.hardware_controller.last_raw_tcp_pose_mm_deg()
        if pose is None:
            raise ValueError(
                "配准结果坐标系为 camera，但 JSON 未包含 capture_tcp_xyzrpy_mm_deg，"
                "且当前没有可用的采集/实机 TCP 位姿。"
            )
        return pose

    def _clear_registered_workpiece_pose(self) -> None:
        self.sim_view.clear_registered_workpiece_pose_result()
        self.sim_view.clear_weld_line_overlay(log=False)
        self._registered_weld_lines_by_id = {}
        self._registered_weld_display_lines_by_id = {}
        self._registered_weld_pose_guides_by_id = {}
        self._registered_weld_pose_skip_reasons_by_id = {}
        self.task_panel.set_tasks([])
        self.simulation_panel.set_scene_status("配准工件已清除")

    def _show_tcp_trajectory(self) -> None:
        points = self.sim_view.tcp_trajectory_points()
        self.simulation_panel.show_geometry()
        self.geometry_view.show_tcp_trajectory(points)
        self.simulation_panel.set_scene_status("轨迹已生成")
        self.status_monitor.set_program("轨迹预览")
        if len(points):
            p = points[-1]
            self.status_monitor.set_tcp_text(f"{p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f}")
