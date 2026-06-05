from __future__ import annotations

from pathlib import Path
from typing import Callable, TypeVar

import numpy as np
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from registration_app.config import (
    DEFAULT_COARSE_MATRIX_PATH,
    DEFAULT_INITIAL_COARSE_MATRIX_PATH,
    DEFAULT_PROFILE_PATH,
    DEFAULT_RESULT_PATH,
)
from registration_app.models import RegistrationMetrics, WorkpiecePoseResult
from registration_app.services.background_worker import BackgroundWorker
from registration_app.services.coordinate_transform import validate_rigid_transform
from registration_app.services.hardware_capture import (
    CaptureResult,
    HardwareConnectionSummary,
    capture_shared_point_cloud_and_tcp,
    connect_default_hardware,
    move_robot_to_default_capture_pose,
    shutdown_hardware,
)
from registration_app.services.point_cloud_filter import filter_registration_points
from registration_app.services.point_cloud_io import load_point_cloud_points
from registration_app.services.registration_pipeline import (
    RegistrationStepResult,
    prepare_registration_points,
    run_centroid_coarse_registration,
    run_fine_registration,
    run_local_roi_registration,
)
from registration_app.services.result_exporter import save_pose_result
from registration_app.services.registration_profile import RegistrationProfile, load_profile, save_profile
from registration_app.services.stl_sampling import sample_stl_surface_points, sample_stl_top_visible_points
from registration_app.services.transform_cache import load_transform_cache, save_transform_cache
from registration_app.widgets.point_cloud_view import PointCloudView
from registration_app.widgets.registration_panel import RegistrationPanel
from registration_app.widgets.result_panel import ResultPanel
from registration_app.widgets.title_bar import RegistrationTitleBar
from welding_app.config import APP_LOGO_PATH, GLOBAL_CAMERA_CAPTURE_PCD
from welding_app.widgets.icon_utils import app_logo_pixmap

APP_TITLE = "邦普自动化规划软件"

T = TypeVar("T")


class MainWindow(QMainWindow):
    NORMAL_MAX_WIDTH = 1280
    NORMAL_MAX_HEIGHT = 860

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowTitle(APP_TITLE)
        logo_pix = app_logo_pixmap(APP_LOGO_PATH, 32)
        if not logo_pix.isNull():
            self.setWindowIcon(QIcon(logo_pix))
        self.resize(1280, 860)
        self._normal_geometry: QRect | None = None
        self._is_app_maximized = False

        self.raw_target_points: np.ndarray | None = None
        self.filtered_target_points: np.ndarray | None = None
        self.sampled_stl_points: np.ndarray | None = None
        self.filtered_stl_points: np.ndarray | None = None
        self.prepared_source_points: np.ndarray | None = None
        self.prepared_target_points: np.ndarray | None = None
        self.stl_path: Path | None = None
        self.current_transform = np.eye(4, dtype=float)
        self.last_coarse_transform: np.ndarray | None = None
        self.coarse_result: RegistrationStepResult | None = None
        self.fine_result: RegistrationStepResult | None = None
        self.capture_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float] | None = None
        self.profile_path = DEFAULT_PROFILE_PATH
        self.profile = self._load_initial_profile()
        self._worker: BackgroundWorker | None = None

        central = QWidget(self)
        central.setObjectName("registrationRoot")
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.title_bar = RegistrationTitleBar(APP_TITLE)
        self.title_bar.minimizeRequested.connect(self.showMinimized)
        self.title_bar.maximizeRequested.connect(self._toggle_maximized)
        self.title_bar.closeRequested.connect(self.close)
        outer.addWidget(self.title_bar)

        content = QWidget()
        content.setObjectName("registrationContent")
        layout = QHBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.panel = RegistrationPanel(self)
        self.view = PointCloudView(self)
        self.results = ResultPanel(self)
        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        splitter.setObjectName("registrationSplitter")
        splitter.addWidget(self.panel)
        splitter.addWidget(self.view)
        splitter.addWidget(self.results)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([300, 760, 340])
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        splitter.setCollapsible(2, False)
        layout.addWidget(splitter, 1)
        outer.addWidget(content, 1)
        self.setCentralWidget(central)

        self.panel.connectHardwareRequested.connect(self._connect_hardware)
        self.panel.moveToCapturePoseRequested.connect(self._move_to_capture_pose)
        self.panel.captureRequested.connect(self._capture_from_hardware)
        self.panel.stlSelected.connect(self._load_stl)
        self.panel.preprocessCloudRequested.connect(self._preprocess_cloud)
        self.panel.sampleStlRequested.connect(self._sample_stl)
        self.panel.preprocessStlRequested.connect(self._preprocess_stl)
        self.panel.prepareRegistrationRequested.connect(self._prepare_registration)
        self.results.coarseRequested.connect(self._run_coarse)
        self.results.fineRequested.connect(self._run_fine)
        self.results.localRoiRequested.connect(self._run_local_roi)
        self.results.secondLocalRoiRequested.connect(self._run_second_local_roi)
        self.results.coarseMatrixSaveRequested.connect(self._save_coarse_matrix)
        self.results.coarseMatrixLoadRequested.connect(self._load_coarse_matrix)
        self.results.initialMatrixClearRequested.connect(self._clear_initial_matrix)
        self.results.exportRequested.connect(self._export_result)
        self.panel.profileLoadRequested.connect(self._load_profile)
        self.panel.profileSaveRequested.connect(self._save_profile)
        self.panel.profileSaveAsRequested.connect(self._save_profile_as)
        self.panel.profileResetRequested.connect(self._reset_profile)
        self.panel.profileChanged.connect(self._profile_changed)

        self.panel.set_capture_path(str(GLOBAL_CAMERA_CAPTURE_PCD))
        self.panel.set_profile(self.profile, self.profile_path)
        self._apply_style()
        self._refresh_view()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self._release_hardware_for_shutdown()
        super().closeEvent(event)

    def is_app_maximized(self) -> bool:
        return self._is_app_maximized

    def _toggle_maximized(self) -> None:
        self._set_app_maximized(not self._is_app_maximized)

    def _set_app_maximized(self, maximized: bool) -> None:
        screen = self.screen()
        if maximized:
            if self._normal_geometry is None:
                self._normal_geometry = self.geometry()
            if screen is not None:
                self.setGeometry(screen.availableGeometry())
        else:
            if self._normal_geometry is not None:
                self.setGeometry(self._normal_geometry)
        self._is_app_maximized = maximized
        self.title_bar.set_maximized(maximized)

    @staticmethod
    def _release_hardware_for_shutdown() -> None:
        shutdown_hardware()

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow {
                background: #07131b;
            }
            QWidget#registrationRoot {
                background: #07131b;
            }
            QWidget#registrationContent {
                background: #07131b;
            }
            QWidget#topNavigationBar {
                background: #050c16;
                border-bottom: 1px solid #0f263c;
            }
            QLabel#appLogo {
                background: transparent;
                margin-right: 2px;
            }
            QLabel#appTitle {
                color: #d9f2ff;
                font-size: 16px;
                font-weight: 700;
            }
            QPushButton#windowToolButton {
                background: transparent;
                color: #8ea5b8;
                border: 0;
                border-radius: 3px;
                padding: 0;
            }
            QPushButton#windowToolButton:hover {
                background: #12304a;
                color: #edf5fc;
            }
            QPushButton#windowToolButton:pressed {
                background: #0d2033;
            }
            QPushButton#windowCloseButton {
                background: transparent;
                color: #8ea5b8;
                border: 0;
                border-radius: 3px;
                padding: 0;
            }
            QPushButton#windowCloseButton:hover {
                background: #8f2f3c;
                color: #ffffff;
            }
            QPushButton#windowCloseButton:pressed {
                background: #6e202b;
            }
            QSplitter#registrationSplitter::handle {
                background: #0b2231;
                width: 2px;
            }
            QSplitter#registrationSplitter::handle:hover {
                background: #1c6b95;
            }
            """
        )

    def _set_status(self, message: str) -> None:
        self.panel.set_status(message)
        self.results.set_status(message)

    def _connect_hardware(self) -> None:
        def on_success(summary: HardwareConnectionSummary) -> None:
            if summary.ok:
                self.panel.set_device_status(
                    f"已连接：机器人 {summary.robot_message or '-'} / 相机 {summary.camera_message or '-'}",
                    ok=True,
                )
                self._set_status("设备已连接，可以拍照采集点云。")
                return
            self.panel.set_device_status(
                f"连接异常：机器人 {summary.robot_message or '-'} / 相机 {summary.camera_message or '-'}",
                ok=False,
            )
            QMessageBox.warning(self, "设备连接异常", "机器人或相机连接失败，请检查设备状态与 SDK 配置。")

        self._run_background("连接设备", connect_default_hardware, on_success)

    def _move_to_capture_pose(self) -> None:
        def on_success(pose: tuple[float, float, float, float, float, float]) -> None:
            self.panel.set_tcp_pose(pose)
            self._set_status("已运动到默认拍照位置，请确认现场安全后拍照采集点云。")

        self._run_background("运动到拍照位置", move_robot_to_default_capture_pose, on_success)

    def _load_initial_profile(self) -> RegistrationProfile:
        if self.profile_path.is_file():
            try:
                return load_profile(self.profile_path)
            except Exception:
                return RegistrationProfile.default()
        profile = RegistrationProfile.default()
        try:
            save_profile(profile, self.profile_path)
        except Exception:
            pass
        return profile

    def _load_profile(self, path: str) -> None:
        try:
            self.profile_path = Path(path)
            self.profile = load_profile(self.profile_path)
            self.panel.set_profile(self.profile, self.profile_path)
            self._set_status(f"已加载参数方案：{self.profile_path}")
            self._refresh_view(reset_camera=False)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "加载参数方案失败", str(exc))

    def _save_profile(self) -> None:
        self.profile = self.panel.profile_from_controls()
        try:
            out = save_profile(self.profile, self.profile_path)
            self.panel.set_profile(self.profile, out)
            self._set_status(f"参数方案已保存：{out}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "保存参数方案失败", str(exc))

    def _save_profile_as(self, path: str) -> None:
        self.profile_path = Path(path)
        self._save_profile()

    def _reset_profile(self) -> None:
        self.profile = RegistrationProfile.default()
        self.panel.set_profile(self.profile, self.profile_path)
        self._set_status("已恢复默认参数，保存后会覆盖当前方案。")
        self._refresh_view(reset_camera=False)

    def _profile_changed(self) -> None:
        self.profile = self.panel.profile_from_controls()
        self._set_status("参数已更新；重新执行对应步骤后生效。")
        self._refresh_view(reset_camera=False)

    def _capture_from_hardware(self) -> None:
        def on_success(result: CaptureResult) -> None:
            self.capture_tcp_xyzrpy_mm_deg = result.tcp_xyzrpy_mm_deg
            self.panel.set_capture_path(str(result.pcd_path))
            self.panel.set_tcp_pose(result.tcp_xyzrpy_mm_deg)
            self._set_status(f"采集完成，正在加载共享点云：{result.pcd_path}")
            self._load_point_cloud(str(result.pcd_path))

        self._run_background("拍照采集", capture_shared_point_cloud_and_tcp, on_success)

    def _load_point_cloud(self, path: str) -> None:
        point_cloud_path = Path(path)

        def task() -> np.ndarray:
            return load_point_cloud_points(point_cloud_path, voxel_size_mm=0.0)

        def on_success(raw_points: np.ndarray) -> None:
            self.raw_target_points = raw_points
            self.filtered_target_points = None
            self.prepared_target_points = None
            self._invalidate_registration_results()
            self._set_status(f"已加载采集点云：{len(raw_points)} 点，请继续预处理点云。")
            self._refresh_view()

        self._run_background("加载点云", task, on_success)

    def _load_stl(self, path: str) -> None:
        self.stl_path = Path(path)
        self.sampled_stl_points = None
        self.filtered_stl_points = None
        self.prepared_source_points = None
        self._invalidate_registration_results()
        self._set_status("已选择 STL，请采样 STL。")
        self._refresh_view()

    def _preprocess_cloud(self) -> None:
        if self.raw_target_points is None:
            QMessageBox.warning(self, "缺少点云", "请先连接相机并拍照采集点云。")
            return

        raw = self.raw_target_points

        def task() -> np.ndarray:
            return filter_registration_points(raw, self.profile.target_filter_config())

        def on_success(filtered: np.ndarray) -> None:
            self.filtered_target_points = filtered
            self.prepared_target_points = None
            self._invalidate_registration_results()
            self._set_status(f"点云预处理完成：{len(filtered)} 点。")
            self._refresh_view()

        self._run_background("预处理点云", task, on_success)

    def _sample_stl(self) -> None:
        if self.stl_path is None:
            QMessageBox.warning(self, "缺少 STL", "请先选择 STL 工件模型。")
            return

        stl_path = self.stl_path

        def task() -> np.ndarray:
            sampling = self.profile.stl_sampling
            if sampling.top_down_enabled:
                return sample_stl_top_visible_points(
                    stl_path,
                    sampling.point_count,
                    min_normal_z=sampling.top_min_normal_z,
                )
            return sample_stl_surface_points(stl_path, sampling.point_count)

        def on_success(sampled: np.ndarray) -> None:
            self.sampled_stl_points = sampled
            self.filtered_stl_points = None
            self.prepared_source_points = None
            self._invalidate_registration_results()
            label = "俯视顶面优先" if self.profile.stl_sampling.top_down_enabled else "均匀表面"
            self._set_status(f"STL 采样完成（{label}）：{len(sampled)} 点，请预处理 STL 点。")
            self._refresh_view()

        self._run_background("采样 STL", task, on_success)

    def _preprocess_stl(self) -> None:
        if self.sampled_stl_points is None:
            QMessageBox.warning(self, "缺少 STL 点", "请先采样 STL。")
            return

        sampled = self.sampled_stl_points

        def task() -> np.ndarray:
            return filter_registration_points(sampled, self.profile.stl_filter_config())

        def on_success(filtered: np.ndarray) -> None:
            self.filtered_stl_points = filtered
            self.prepared_source_points = None
            self._invalidate_registration_results()
            self._set_status(f"STL 点预处理完成：{len(filtered)} 点。")
            self._refresh_view()

        self._run_background("预处理 STL 点", task, on_success)

    def _prepare_registration(self) -> None:
        if self.filtered_target_points is None or self.filtered_stl_points is None:
            QMessageBox.warning(self, "缺少数据", "请先完成点云和 STL 点的预处理。")
            return

        source = self.filtered_stl_points
        target = self.filtered_target_points

        def task() -> tuple[np.ndarray, np.ndarray]:
            reg = self.profile.registration
            return prepare_registration_points(
                source,
                target,
                source_config=self.profile.stl_filter_config(),
                target_config=self.profile.target_filter_config(),
                top_down_registration=reg.top_down_registration,
                top_layer_grid_mm=reg.top_layer_grid_mm,
                top_layer_z_band_mm=reg.top_layer_z_band_mm,
            )

        def on_success(prepared: tuple[np.ndarray, np.ndarray]) -> None:
            self.prepared_source_points, self.prepared_target_points = prepared
            self.current_transform = np.eye(4, dtype=float)
            self._invalidate_registration_results()
            self._set_status(
                f"配准数据已准备：STL {prepared[0].shape[0]} 点，点云 {prepared[1].shape[0]} 点，可以粗配准。"
            )
            self._refresh_view()

        self._run_background("准备配准数据", task, on_success)

    def _run_coarse(self) -> None:
        if not self._has_prepared_inputs():
            return

        source = self.prepared_source_points
        target = self.prepared_target_points
        assert source is not None and target is not None

        def task() -> RegistrationStepResult:
            reg = self.profile.registration
            return run_centroid_coarse_registration(
                source,
                target,
                already_prepared=True,
                use_feature_registration=reg.coarse_use_feature_registration,
                feature_voxel_ratio=reg.coarse_feature_voxel_ratio,
                ransac_iterations=reg.coarse_ransac_iterations,
                ransac_confidence_checks=reg.coarse_ransac_confidence_checks,
                top_down_registration=reg.top_down_registration,
                top_layer_grid_mm=reg.top_layer_grid_mm,
                top_layer_z_band_mm=reg.top_layer_z_band_mm,
            )

        def on_success(result: RegistrationStepResult) -> None:
            self.coarse_result = result
            self.fine_result = None
            self.current_transform = result.transform
            self.last_coarse_transform = result.transform.copy()
            self.results.set_transform(self.current_transform)
            self.results.set_metrics(result)
            if result.global_fitness < 0.35:
                self._set_status(
                    f"粗配准完成，但全局 fitness={result.global_fitness:.2f} 偏低，请检查预览再精配准。"
                )
            else:
                self._set_status("粗配准完成，可以继续精配准。")
            self._refresh_view(reset_camera=False)

        self._run_background("粗配准", task, on_success)

    def _run_fine(self) -> None:
        if not self._has_prepared_inputs():
            return

        source = self.prepared_source_points
        target = self.prepared_target_points
        initial = self.current_transform.copy()
        assert source is not None and target is not None

        def task() -> RegistrationStepResult:
            reg = self.profile.registration
            return run_fine_registration(
                source,
                target,
                initial,
                max_correspondence_distance_mm=reg.fine_max_correspondence_distance_mm,
                use_point_to_plane=reg.fine_use_point_to_plane,
                already_prepared=True,
                icp_max_iteration=reg.icp_max_iteration,
                top_down_registration=reg.top_down_registration,
                top_layer_grid_mm=reg.top_layer_grid_mm,
                top_layer_z_band_mm=reg.top_layer_z_band_mm,
            )

        def on_success(result: RegistrationStepResult) -> None:
            self.fine_result = result
            self.current_transform = result.transform
            self.results.set_transform(self.current_transform)
            self.results.set_metrics(result)
            if result.global_fitness < 0.5:
                self._set_status(
                    f"精配准完成，但全局 fitness={result.global_fitness:.2f} 偏低，请确认预览重合后再导出。"
                )
            else:
                self._set_status("精配准完成，可以导出结果。")
            self._refresh_view(reset_camera=False)

        self._run_background("精配准", task, on_success)

    def _save_coarse_matrix(self) -> None:
        source = self.last_coarse_transform if self.last_coarse_transform is not None else self.current_transform
        path, _ = QFileDialog.getSaveFileName(
            self,
            "保存粗配准矩阵",
            str(DEFAULT_COARSE_MATRIX_PATH),
            "JSON (*.json)",
        )
        if not path:
            return
        try:
            out = save_transform_cache(source, Path(path), label="coarse")
            self._set_status(f"粗配准矩阵已保存：{out}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "保存粗配准矩阵失败", str(exc))

    def _load_coarse_matrix(self) -> None:
        # 直接加载默认粗配准初值矩阵，无需再弹出文件选择对话框；缺失时才回退到选择。
        if DEFAULT_INITIAL_COARSE_MATRIX_PATH.is_file():
            path = str(DEFAULT_INITIAL_COARSE_MATRIX_PATH)
        else:
            start_path = str(DEFAULT_COARSE_MATRIX_PATH if DEFAULT_COARSE_MATRIX_PATH.exists() else DEFAULT_COARSE_MATRIX_PATH.parent)
            path, _ = QFileDialog.getOpenFileName(
                self,
                "加载粗配准矩阵",
                start_path,
                "JSON (*.json);;All Files (*.*)",
            )
            if not path:
                return
        try:
            cache = load_transform_cache(Path(path))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "加载粗配准矩阵失败", str(exc))
            return
        self.current_transform = cache.transform_4x4.copy()
        self.last_coarse_transform = cache.transform_4x4.copy()
        self.coarse_result = None
        self.fine_result = None
        self.results.set_transform(self.current_transform)
        self._set_status(f"已加载粗配准矩阵：{cache.path}，可以继续精配准。")
        self._refresh_view(reset_camera=False)

    def _clear_initial_matrix(self) -> None:
        self.current_transform = np.eye(4, dtype=float)
        self.last_coarse_transform = None
        self.coarse_result = None
        self.fine_result = None
        self.results.set_transform(self.current_transform)
        self._set_status("当前初值已清空为单位矩阵。")
        self._refresh_view(reset_camera=False)

    def _run_local_roi(self) -> None:
        reg = self.profile.registration
        self._run_local_roi_refine(
            title="局部 ROI 精配准",
            roi_distance_mm=reg.local_roi_distance_mm,
            correspondence_distance_mm=reg.local_roi_correspondence_distance_mm,
            iteration_count=reg.local_roi_icp_iteration,
        )

    def _run_second_local_roi(self) -> None:
        reg = self.profile.registration
        self._run_local_roi_refine(
            title="二次局部精配准",
            roi_distance_mm=reg.second_local_roi_distance_mm,
            correspondence_distance_mm=reg.second_local_roi_correspondence_distance_mm,
            iteration_count=reg.second_local_roi_icp_iteration,
        )

    def _run_local_roi_refine(
        self,
        *,
        title: str,
        roi_distance_mm: float,
        correspondence_distance_mm: float,
        iteration_count: int,
    ) -> None:
        if not self._has_prepared_inputs():
            return

        source = self.prepared_source_points
        target = self.prepared_target_points
        initial = self.current_transform.copy()
        assert source is not None and target is not None

        def task() -> RegistrationStepResult:
            reg = self.profile.registration
            return run_local_roi_registration(
                source,
                target,
                initial,
                roi_distance_mm=roi_distance_mm,
                max_correspondence_distance_mm=correspondence_distance_mm,
                use_point_to_plane=reg.fine_use_point_to_plane,
                already_prepared=True,
                icp_max_iteration=iteration_count,
                top_down_registration=reg.top_down_registration,
                top_layer_grid_mm=reg.top_layer_grid_mm,
                top_layer_z_band_mm=reg.top_layer_z_band_mm,
            )

        def on_success(result: RegistrationStepResult) -> None:
            self.fine_result = result
            self.current_transform = result.transform
            self.results.set_transform(self.current_transform)
            self.results.set_metrics(result)
            self._set_status(
                f"{title}完成：fitness={result.global_fitness:.3f}, rmse={result.global_rmse_mm:.3f} mm，可以继续精修或导出。"
            )
            self._refresh_view(reset_camera=False)

        self._run_background(title, task, on_success)

    def _export_result(self) -> None:
        if self.stl_path is None or self.prepared_target_points is None or self.prepared_source_points is None:
            QMessageBox.warning(self, "缺少数据", "请先完成采集、预处理并准备配准数据。")
            return
        if self.capture_tcp_xyzrpy_mm_deg is None:
            QMessageBox.warning(self, "缺少 TCP", "请先通过相机拍照采集，软件会自动记录拍照时 TCP。")
            return
        if not validate_rigid_transform(self.current_transform):
            QMessageBox.warning(self, "位姿无效", "当前变换矩阵不是合法刚体变换。")
            return

        metrics_source = self.fine_result or self.coarse_result
        if metrics_source is not None and metrics_source.global_fitness < 0.5:
            reply = QMessageBox.warning(
                self,
                "配准质量偏低",
                f"全局 fitness={metrics_source.global_fitness:.2f}，"
                f"global rmse={metrics_source.global_rmse_mm:.1f} mm。\n"
                "预览中若 STL 与点云未重合，导出后仿真也会错位。仍要导出吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出配准结果",
            str(DEFAULT_RESULT_PATH),
            "JSON (*.json)",
        )
        if not path:
            return

        if metrics_source is None:
            metrics = RegistrationMetrics(
                coarse_method="none",
                fine_method="none",
                fitness=0.0,
                rmse_mm=0.0,
                source_point_count=len(self.prepared_target_points),
                sampled_stl_point_count=len(self.prepared_source_points),
                duration_ms=0,
            )
        else:
            metrics = RegistrationMetrics(
                coarse_method=self.coarse_result.method if self.coarse_result else "none",
                fine_method=self.fine_result.method if self.fine_result else "none",
                fitness=metrics_source.fitness,
                rmse_mm=metrics_source.rmse_mm,
                source_point_count=len(self.prepared_target_points),
                sampled_stl_point_count=len(self.prepared_source_points),
                duration_ms=metrics_source.duration_ms,
                global_fitness=metrics_source.global_fitness,
                global_rmse_mm=metrics_source.global_rmse_mm,
            )
        result = WorkpiecePoseResult(
            workpiece_id=self.stl_path.stem,
            workpiece_name=self.stl_path.stem,
            stl_path=self.stl_path,
            transform_4x4=self.current_transform,
            metrics=metrics,
            frame="camera",
            capture_tcp_xyzrpy_mm_deg=self.capture_tcp_xyzrpy_mm_deg,
        )
        try:
            out = save_pose_result(result, Path(path))
            self._set_status(f"已导出：{out}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "导出失败", str(exc))

    def _has_prepared_inputs(self) -> bool:
        if self.prepared_source_points is None or self.prepared_target_points is None:
            QMessageBox.warning(self, "缺少数据", "请先完成预处理并点击“准备配准数据”。")
            return False
        return True

    def _invalidate_registration_results(self) -> None:
        self.coarse_result = None
        self.fine_result = None
        self.last_coarse_transform = None

    def _run_background(self, label: str, fn: Callable[[], T], on_success: Callable[[T], None]) -> None:
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.warning(self, "任务进行中", "请等待当前步骤完成后再继续。")
            return
        self.panel.set_busy(True)
        self.results.set_busy(True)
        self._set_status(f"{label}中...")
        worker = BackgroundWorker(fn)
        self._worker = worker

        def handle_finished(result: T) -> None:
            self.panel.set_busy(False)
            self.results.set_busy(False)
            self._worker = None
            on_success(result)

        def handle_error(message: str) -> None:
            self.panel.set_busy(False)
            self.results.set_busy(False)
            self._worker = None
            QMessageBox.critical(self, f"{label}失败", message)

        worker.finished.connect(handle_finished)
        worker.error.connect(handle_error)
        worker.start()

    def _refresh_view(self, *, reset_camera: bool = True) -> None:
        target = self.filtered_target_points if self.filtered_target_points is not None else self.raw_target_points
        source = (
            self.prepared_source_points
            if self.prepared_source_points is not None
            else self.filtered_stl_points
            if self.filtered_stl_points is not None
            else self.sampled_stl_points
        )
        self.view.show_scene(
            target,
            source,
            self.stl_path,
            self.current_transform,
            reset_camera=reset_camera,
            max_display_points=self.profile.display.max_display_points,
            target_point_size=self.profile.display.target_point_size,
            stl_point_size=self.profile.display.stl_point_size,
            mesh_opacity=self.profile.display.mesh_opacity,
        )
