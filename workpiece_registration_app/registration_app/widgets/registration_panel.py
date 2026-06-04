from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from registration_app.services.registration_profile import (
    DisplayProfile,
    FilterProfile,
    RegistrationAlgorithmProfile,
    RegistrationProfile,
    StlSamplingProfile,
)


class RegistrationPanel(QWidget):
    connectHardwareRequested = Signal()
    captureRequested = Signal()
    stlSelected = Signal(str)
    preprocessCloudRequested = Signal()
    sampleStlRequested = Signal()
    preprocessStlRequested = Signal()
    prepareRegistrationRequested = Signal()
    coarseRequested = Signal()
    fineRequested = Signal()
    localRoiRequested = Signal()
    secondLocalRoiRequested = Signal()
    coarseMatrixSaveRequested = Signal()
    coarseMatrixLoadRequested = Signal()
    initialMatrixClearRequested = Signal()
    exportRequested = Signal()
    profileLoadRequested = Signal(str)
    profileSaveRequested = Signal()
    profileSaveAsRequested = Signal(str)
    profileResetRequested = Signal()
    profileChanged = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("registrationPanel")
        self.setMinimumWidth(370)
        self.setMaximumWidth(430)
        self._updating_profile = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        title = QLabel("点云工件配准")
        title.setObjectName("panelTitle")
        subtitle = QLabel("相机采集 -> TCP记录 -> STL配准 -> 导出仿真位姿")
        subtitle.setObjectName("panelSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("panelTabs")
        self.tabs.addTab(self._build_workflow_tab(), "流程")
        self.tabs.addTab(self._build_profile_tab(), "参数方案")
        layout.addWidget(self.tabs, 1)
        self._apply_style()

    def set_status(self, message: str) -> None:
        self.status.setText(message)

    def set_device_status(self, message: str, *, ok: bool | None = None) -> None:
        self.device_status.setText(message)
        state = "unknown" if ok is None else "ok" if ok else "bad"
        self.device_status.setProperty("state", state)
        self.device_status.style().unpolish(self.device_status)
        self.device_status.style().polish(self.device_status)

    def set_capture_path(self, path: str) -> None:
        self.capture_path.setText(path)

    def set_tcp_pose(self, pose: Iterable[float]) -> None:
        values = tuple(float(v) for v in pose)
        if len(values) != 6:
            self.tcp_pose.clear()
            return
        self.tcp_pose.setText(
            f"X {values[0]:.3f}, Y {values[1]:.3f}, Z {values[2]:.3f}, "
            f"Rx {values[3]:.3f}, Ry {values[4]:.3f}, Rz {values[5]:.3f}"
        )

    def set_busy(self, busy: bool) -> None:
        for button in self._buttons:
            button.setEnabled(not busy)

    def set_profile(self, profile: RegistrationProfile, path: Path | None = None) -> None:
        self._updating_profile = True
        try:
            self.profile_name.setText(profile.name)
            self.profile_path.setText(str(path or ""))
            self._set_filter_controls("target", profile.target_filter)
            self._set_filter_controls("stl", profile.stl_filter)
            self.stl_sample_count.setValue(int(profile.stl_sampling.point_count))
            self.stl_top_down.setChecked(bool(profile.stl_sampling.top_down_enabled))
            self.stl_top_min_normal_z.setValue(float(profile.stl_sampling.top_min_normal_z))
            reg = profile.registration
            self.reg_top_down.setChecked(bool(reg.top_down_registration))
            self.reg_top_grid.setValue(float(reg.top_layer_grid_mm))
            self.reg_top_band.setValue(float(reg.top_layer_z_band_mm))
            self.coarse_feature.setChecked(bool(reg.coarse_use_feature_registration))
            self.coarse_voxel_ratio.setValue(float(reg.coarse_feature_voxel_ratio))
            self.coarse_ransac_iterations.setValue(int(reg.coarse_ransac_iterations))
            self.coarse_ransac_checks.setValue(int(reg.coarse_ransac_confidence_checks))
            self.fine_distance.setValue(float(reg.fine_max_correspondence_distance_mm))
            self.fine_point_to_plane.setChecked(bool(reg.fine_use_point_to_plane))
            self.icp_iterations.setValue(int(reg.icp_max_iteration))
            self.local_roi_distance.setValue(float(reg.local_roi_distance_mm))
            self.local_roi_correspondence.setValue(float(reg.local_roi_correspondence_distance_mm))
            self.local_roi_iterations.setValue(int(reg.local_roi_icp_iteration))
            self.second_local_roi_distance.setValue(float(reg.second_local_roi_distance_mm))
            self.second_local_roi_correspondence.setValue(float(reg.second_local_roi_correspondence_distance_mm))
            self.second_local_roi_iterations.setValue(int(reg.second_local_roi_icp_iteration))
            self.display_max_points.setValue(int(profile.display.max_display_points))
            self.display_target_size.setValue(float(profile.display.target_point_size))
            self.display_stl_size.setValue(float(profile.display.stl_point_size))
            self.display_mesh_opacity.setValue(float(profile.display.mesh_opacity))
        finally:
            self._updating_profile = False

    def profile_from_controls(self) -> RegistrationProfile:
        return RegistrationProfile(
            name=self.profile_name.text().strip() or "default",
            target_filter=self._filter_from_controls("target"),
            stl_filter=self._filter_from_controls("stl"),
            stl_sampling=StlSamplingProfile(
                point_count=int(self.stl_sample_count.value()),
                top_down_enabled=bool(self.stl_top_down.isChecked()),
                top_min_normal_z=float(self.stl_top_min_normal_z.value()),
            ),
            registration=RegistrationAlgorithmProfile(
                top_down_registration=bool(self.reg_top_down.isChecked()),
                top_layer_grid_mm=float(self.reg_top_grid.value()),
                top_layer_z_band_mm=float(self.reg_top_band.value()),
                fine_max_correspondence_distance_mm=float(self.fine_distance.value()),
                fine_use_point_to_plane=bool(self.fine_point_to_plane.isChecked()),
                coarse_use_feature_registration=bool(self.coarse_feature.isChecked()),
                coarse_feature_voxel_ratio=float(self.coarse_voxel_ratio.value()),
                coarse_ransac_iterations=int(self.coarse_ransac_iterations.value()),
                coarse_ransac_confidence_checks=int(self.coarse_ransac_checks.value()),
                icp_max_iteration=int(self.icp_iterations.value()),
                local_roi_distance_mm=float(self.local_roi_distance.value()),
                local_roi_correspondence_distance_mm=float(self.local_roi_correspondence.value()),
                local_roi_icp_iteration=int(self.local_roi_iterations.value()),
                second_local_roi_distance_mm=float(self.second_local_roi_distance.value()),
                second_local_roi_correspondence_distance_mm=float(self.second_local_roi_correspondence.value()),
                second_local_roi_icp_iteration=int(self.second_local_roi_iterations.value()),
            ),
            display=DisplayProfile(
                max_display_points=int(self.display_max_points.value()),
                target_point_size=float(self.display_target_size.value()),
                stl_point_size=float(self.display_stl_size.value()),
                mesh_opacity=float(self.display_mesh_opacity.value()),
            ),
        )

    def _build_workflow_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("workflowTab")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(12)

        hardware_group, hardware_layout = self._section("01", "设备与采集")
        self.device_status = QLabel("未连接")
        self.device_status.setObjectName("statusPill")
        self.capture_path = QLineEdit()
        self.capture_path.setReadOnly(True)
        self.capture_path.setPlaceholderText("拍照后自动写入共享点云文件")
        self.tcp_pose = QLineEdit()
        self.tcp_pose.setReadOnly(True)
        self.tcp_pose.setPlaceholderText("拍照时自动读取机器人 TCP")
        self.btn_connect = QPushButton("连接机器人与相机")
        self.btn_capture = QPushButton("拍照采集点云")
        self.btn_capture.setObjectName("primaryButton")
        hardware_layout.addWidget(self.device_status)
        hardware_layout.addWidget(self._caption("共享点云文件"))
        hardware_layout.addWidget(self.capture_path)
        hardware_layout.addWidget(self._caption("采集时刻 TCP (mm, deg)"))
        hardware_layout.addWidget(self.tcp_pose)
        hardware_layout.addWidget(self.btn_connect)
        hardware_layout.addWidget(self.btn_capture)
        layout.addWidget(hardware_group)

        stl_group, stl_layout = self._section("02", "工件模型")
        self.stl_path = QLineEdit()
        self.stl_path.setReadOnly(True)
        self.stl_path.setPlaceholderText("选择待配准的 STL 工件模型")
        self.btn_stl = QPushButton("选择 STL")
        stl_layout.addWidget(self.stl_path)
        stl_layout.addWidget(self.btn_stl)
        layout.addWidget(stl_group)

        prepare_group, prepare_layout = self._section("03", "数据准备")
        self.btn_preprocess_cloud = QPushButton("预处理点云")
        self.btn_sample_stl = QPushButton("采样 STL")
        self.btn_preprocess_stl = QPushButton("预处理 STL 点")
        self.btn_prepare_registration = QPushButton("准备配准数据")
        for button in (
            self.btn_preprocess_cloud,
            self.btn_sample_stl,
            self.btn_preprocess_stl,
            self.btn_prepare_registration,
        ):
            prepare_layout.addWidget(button)
        layout.addWidget(prepare_group)

        action_group, action_layout = self._section("04", "配准与输出")
        row = QHBoxLayout()
        self.btn_coarse = QPushButton("自动粗配准")
        self.btn_fine = QPushButton("精配准 ICP")
        row.addWidget(self.btn_coarse)
        row.addWidget(self.btn_fine)
        roi_row = QHBoxLayout()
        self.btn_local_roi = QPushButton("局部 ROI 精配准")
        self.btn_second_local_roi = QPushButton("二次局部精配准")
        roi_row.addWidget(self.btn_local_roi)
        roi_row.addWidget(self.btn_second_local_roi)
        matrix_row = QHBoxLayout()
        self.btn_save_coarse_matrix = QPushButton("保存粗配准矩阵")
        self.btn_load_coarse_matrix = QPushButton("加载粗配准矩阵")
        matrix_row.addWidget(self.btn_save_coarse_matrix)
        matrix_row.addWidget(self.btn_load_coarse_matrix)
        self.btn_clear_initial_matrix = QPushButton("清空当前初值")
        self.btn_export = QPushButton("导出结果 JSON")
        self.status = QLabel("请先连接设备并拍照采集点云。")
        self.status.setObjectName("stepStatus")
        self.status.setWordWrap(True)
        action_layout.addLayout(row)
        action_layout.addLayout(roi_row)
        action_layout.addLayout(matrix_row)
        action_layout.addWidget(self.btn_clear_initial_matrix)
        action_layout.addWidget(self.btn_export)
        action_layout.addWidget(self.status)
        layout.addWidget(action_group)
        layout.addStretch(1)

        self.btn_connect.clicked.connect(self.connectHardwareRequested)
        self.btn_capture.clicked.connect(self.captureRequested)
        self.btn_stl.clicked.connect(self._choose_stl)
        self.btn_preprocess_cloud.clicked.connect(self.preprocessCloudRequested)
        self.btn_sample_stl.clicked.connect(self.sampleStlRequested)
        self.btn_preprocess_stl.clicked.connect(self.preprocessStlRequested)
        self.btn_prepare_registration.clicked.connect(self.prepareRegistrationRequested)
        self.btn_coarse.clicked.connect(self.coarseRequested)
        self.btn_fine.clicked.connect(self.fineRequested)
        self.btn_local_roi.clicked.connect(self.localRoiRequested)
        self.btn_second_local_roi.clicked.connect(self.secondLocalRoiRequested)
        self.btn_save_coarse_matrix.clicked.connect(self.coarseMatrixSaveRequested)
        self.btn_load_coarse_matrix.clicked.connect(self.coarseMatrixLoadRequested)
        self.btn_clear_initial_matrix.clicked.connect(self.initialMatrixClearRequested)
        self.btn_export.clicked.connect(self.exportRequested)
        self._buttons = (
            self.btn_connect,
            self.btn_capture,
            self.btn_stl,
            self.btn_preprocess_cloud,
            self.btn_sample_stl,
            self.btn_preprocess_stl,
            self.btn_prepare_registration,
            self.btn_coarse,
            self.btn_fine,
            self.btn_local_roi,
            self.btn_second_local_roi,
            self.btn_save_coarse_matrix,
            self.btn_load_coarse_matrix,
            self.btn_clear_initial_matrix,
            self.btn_export,
        )
        return tab

    def _build_profile_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setObjectName("profileScroll")
        scroll.setWidgetResizable(True)
        scroll.viewport().setObjectName("profileViewport")
        body = QWidget()
        body.setObjectName("profileScrollBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(12)

        profile_group, profile_layout = self._section("P", "参数方案")
        self.profile_name = QLineEdit()
        self.profile_path = QLineEdit()
        self.profile_path.setReadOnly(True)
        profile_layout.addWidget(self._caption("方案名称"))
        profile_layout.addWidget(self.profile_name)
        profile_layout.addWidget(self._caption("方案文件"))
        profile_layout.addWidget(self.profile_path)
        row1 = QHBoxLayout()
        self.btn_profile_load = QPushButton("加载")
        self.btn_profile_save = QPushButton("保存")
        self.btn_profile_save_as = QPushButton("另存为")
        row1.addWidget(self.btn_profile_load)
        row1.addWidget(self.btn_profile_save)
        row1.addWidget(self.btn_profile_save_as)
        self.btn_profile_reset = QPushButton("恢复默认")
        profile_layout.addLayout(row1)
        profile_layout.addWidget(self.btn_profile_reset)
        layout.addWidget(profile_group)

        layout.addWidget(self._filter_section("T", "点云预处理", "target"))
        layout.addWidget(self._filter_section("S", "STL 点预处理", "stl"))
        layout.addWidget(self._stl_sampling_section())
        layout.addWidget(self._registration_section())
        layout.addWidget(self._display_section())
        layout.addStretch(1)
        scroll.setWidget(body)

        self.btn_profile_load.clicked.connect(self._choose_profile)
        self.btn_profile_save.clicked.connect(self.profileSaveRequested)
        self.btn_profile_save_as.clicked.connect(self._choose_profile_save_as)
        self.btn_profile_reset.clicked.connect(self.profileResetRequested)
        self._connect_profile_changes()
        return scroll

    def _filter_section(self, number: str, title: str, prefix: str) -> QFrame:
        frame, layout = self._section(number, title)
        form = QFormLayout()
        controls = {
            "voxel_size_mm": self._double(0.0, 20.0, 0.1, 3),
            "nb_neighbors": self._int(2, 200, 1),
            "std_ratio": self._double(0.1, 10.0, 0.1, 2),
            "max_points": self._int(100, 1_000_000, 1000),
            "remove_dominant_plane": QCheckBox("启用"),
            "plane_distance_mm": self._double(0.01, 20.0, 0.1, 3),
            "min_plane_points": self._int(3, 10000, 10),
            "max_plane_removal_ratio": self._double(0.1, 1.0, 0.005, 3),
            "extract_top_visible_layer": QCheckBox("启用"),
            "top_layer_grid_mm": self._double(0.2, 50.0, 0.1, 2),
            "top_layer_z_band_mm": self._double(0.0, 50.0, 0.1, 2),
            "filter_camera_facing_normals": QCheckBox("启用"),
            "camera_facing_normal_z_max": self._double(-1.0, 1.0, 0.05, 2),
        }
        setattr(self, f"{prefix}_filter_controls", controls)
        labels = {
            "voxel_size_mm": "体素大小 mm",
            "nb_neighbors": "离群邻域数",
            "std_ratio": "离群阈值",
            "max_points": "最大点数",
            "remove_dominant_plane": "去主平面",
            "plane_distance_mm": "平面距离 mm",
            "min_plane_points": "最少平面点",
            "max_plane_removal_ratio": "最大去平面比例",
            "extract_top_visible_layer": "提取可见顶层",
            "top_layer_grid_mm": "顶层网格 mm",
            "top_layer_z_band_mm": "顶层厚度 mm",
            "filter_camera_facing_normals": "法向过滤",
            "camera_facing_normal_z_max": "法向 Z 阈值",
        }
        for key, control in controls.items():
            form.addRow(labels[key], control)
        layout.addLayout(form)
        return frame

    def _stl_sampling_section(self) -> QFrame:
        frame, layout = self._section("M", "STL 采样")
        form = QFormLayout()
        self.stl_sample_count = self._int(100, 500_000, 1000)
        self.stl_top_down = QCheckBox("启用")
        self.stl_top_min_normal_z = self._double(-1.0, 1.0, 0.05, 2)
        form.addRow("采样点数", self.stl_sample_count)
        form.addRow("顶面优先", self.stl_top_down)
        form.addRow("顶面法向阈值", self.stl_top_min_normal_z)
        layout.addLayout(form)
        return frame

    def _registration_section(self) -> QFrame:
        frame, layout = self._section("R", "粗配准 / ICP")
        form = QFormLayout()
        self.reg_top_down = QCheckBox("启用")
        self.reg_top_grid = self._double(0.2, 50.0, 0.1, 2)
        self.reg_top_band = self._double(0.0, 50.0, 0.1, 2)
        self.coarse_feature = QCheckBox("启用")
        self.coarse_voxel_ratio = self._double(0.001, 0.2, 0.001, 4)
        self.coarse_ransac_iterations = self._int(100, 1_000_000, 1000)
        self.coarse_ransac_checks = self._int(10, 10000, 10)
        self.fine_distance = self._double(0.2, 50.0, 0.1, 2)
        self.fine_point_to_plane = QCheckBox("启用")
        self.icp_iterations = self._int(1, 1000, 5)
        self.local_roi_distance = self._double(0.5, 80.0, 0.5, 2)
        self.local_roi_correspondence = self._double(0.2, 30.0, 0.1, 2)
        self.local_roi_iterations = self._int(1, 1000, 5)
        self.second_local_roi_distance = self._double(0.5, 80.0, 0.5, 2)
        self.second_local_roi_correspondence = self._double(0.2, 30.0, 0.1, 2)
        self.second_local_roi_iterations = self._int(1, 1000, 5)
        form.addRow("俯视配准", self.reg_top_down)
        form.addRow("顶层网格 mm", self.reg_top_grid)
        form.addRow("顶层厚度 mm", self.reg_top_band)
        form.addRow("FPFH 粗配准", self.coarse_feature)
        form.addRow("特征体素比例", self.coarse_voxel_ratio)
        form.addRow("RANSAC 迭代", self.coarse_ransac_iterations)
        form.addRow("RANSAC 检查", self.coarse_ransac_checks)
        form.addRow("ICP 对应距离 mm", self.fine_distance)
        form.addRow("点到面 ICP", self.fine_point_to_plane)
        form.addRow("ICP 迭代次数", self.icp_iterations)
        form.addRow("局部 ROI 半径 mm", self.local_roi_distance)
        form.addRow("局部 ROI 对应距离 mm", self.local_roi_correspondence)
        form.addRow("局部 ROI 迭代次数", self.local_roi_iterations)
        form.addRow("二次 ROI 半径 mm", self.second_local_roi_distance)
        form.addRow("二次 ROI 对应距离 mm", self.second_local_roi_correspondence)
        form.addRow("二次 ROI 迭代次数", self.second_local_roi_iterations)
        layout.addLayout(form)
        return frame

    def _display_section(self) -> QFrame:
        frame, layout = self._section("V", "显示")
        form = QFormLayout()
        self.display_max_points = self._int(100, 1_000_000, 1000)
        self.display_target_size = self._double(1.0, 20.0, 0.5, 1)
        self.display_stl_size = self._double(1.0, 20.0, 0.5, 1)
        self.display_mesh_opacity = self._double(0.0, 1.0, 0.05, 2)
        form.addRow("最大显示点数", self.display_max_points)
        form.addRow("点云点大小", self.display_target_size)
        form.addRow("STL 点大小", self.display_stl_size)
        form.addRow("STL 透明度", self.display_mesh_opacity)
        layout.addLayout(form)
        return frame

    def _set_filter_controls(self, prefix: str, config: FilterProfile) -> None:
        controls = getattr(self, f"{prefix}_filter_controls")
        for key, control in controls.items():
            value = getattr(config, key)
            if isinstance(control, QCheckBox):
                control.setChecked(bool(value))
            else:
                control.setValue(value)

    def _filter_from_controls(self, prefix: str) -> FilterProfile:
        controls = getattr(self, f"{prefix}_filter_controls")
        values = {}
        for key, control in controls.items():
            if isinstance(control, QCheckBox):
                values[key] = bool(control.isChecked())
            else:
                values[key] = control.value()
        return FilterProfile(**values)

    def _connect_profile_changes(self) -> None:
        controls = [self.profile_name]
        for attr in ("target_filter_controls", "stl_filter_controls"):
            controls.extend(getattr(self, attr).values())
        controls.extend(
            [
                self.stl_sample_count,
                self.stl_top_down,
                self.stl_top_min_normal_z,
                self.reg_top_down,
                self.reg_top_grid,
                self.reg_top_band,
                self.coarse_feature,
                self.coarse_voxel_ratio,
                self.coarse_ransac_iterations,
                self.coarse_ransac_checks,
                self.fine_distance,
                self.fine_point_to_plane,
                self.icp_iterations,
                self.local_roi_distance,
                self.local_roi_correspondence,
                self.local_roi_iterations,
                self.second_local_roi_distance,
                self.second_local_roi_correspondence,
                self.second_local_roi_iterations,
                self.display_max_points,
                self.display_target_size,
                self.display_stl_size,
                self.display_mesh_opacity,
            ]
        )
        for control in controls:
            if isinstance(control, QLineEdit):
                control.textChanged.connect(self._emit_profile_changed)
            elif isinstance(control, QCheckBox):
                control.stateChanged.connect(self._emit_profile_changed)
            else:
                control.valueChanged.connect(self._emit_profile_changed)

    def _emit_profile_changed(self, *_args) -> None:
        if not self._updating_profile:
            self.profileChanged.emit()

    def _choose_stl(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择 STL", "", "STL (*.stl);;All Files (*)")
        if path:
            self.stl_path.setText(path)
            self.stlSelected.emit(path)

    def _choose_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "加载参数方案", "", "JSON (*.json);;All Files (*)")
        if path:
            self.profileLoadRequested.emit(path)

    def _choose_profile_save_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "另存参数方案", self.profile_path.text(), "JSON (*.json)")
        if path:
            self.profileSaveAsRequested.emit(path)

    def _section(self, number: str, title: str) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame(self)
        frame.setObjectName("panelSection")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.setSpacing(8)
        header = QHBoxLayout()
        badge = QLabel(number)
        badge.setObjectName("sectionBadge")
        label = QLabel(title)
        label.setObjectName("sectionTitle")
        header.addWidget(badge)
        header.addWidget(label)
        header.addStretch(1)
        layout.addLayout(header)
        return frame, layout

    @staticmethod
    def _caption(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("fieldCaption")
        return label

    @staticmethod
    def _int(minimum: int, maximum: int, step: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setSingleStep(step)
        return spin

    @staticmethod
    def _double(minimum: float, maximum: float, step: float, decimals: int) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(decimals)
        spin.setSingleStep(step)
        return spin

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget#registrationPanel {
                background: #07131b;
                color: #d7edf7;
                border-right: 1px solid #16405c;
            }
            QWidget#workflowTab,
            QWidget#profileScrollBody {
                background: #07131b;
                color: #d7edf7;
            }
            QLabel {
                color: #c7e2ee;
                background: transparent;
                border: 0;
            }
            QLabel#panelTitle {
                color: #f4fbff;
                font-size: 20px;
                font-weight: 700;
            }
            QLabel#panelSubtitle {
                color: #7fa6ba;
                font-size: 12px;
                padding-bottom: 4px;
            }
            QTabWidget::pane {
                border: 0;
                background: #07131b;
            }
            QTabBar::tab {
                color: #9fc6d7;
                background: #081c29;
                border: 1px solid #1d5577;
                border-bottom: 0;
                padding: 7px 18px;
                margin-right: 4px;
                border-top-left-radius: 5px;
                border-top-right-radius: 5px;
            }
            QTabBar::tab:selected {
                color: #ffffff;
                background: #0b2a3e;
                border-color: #38a3d6;
            }
            QScrollArea#profileScroll {
                border: 0;
                background: #07131b;
            }
            QScrollArea#profileScroll > QWidget,
            QScrollArea#profileScroll QWidget#qt_scrollarea_viewport,
            QWidget#profileViewport {
                background: #07131b;
            }
            QFrame#panelSection {
                border: 1px solid #1d5577;
                border-radius: 6px;
                background: #081c29;
            }
            QLabel#sectionBadge {
                color: #07131b;
                background: #38c5ff;
                border-radius: 4px;
                padding: 2px 7px;
                font-weight: 800;
                font-size: 11px;
            }
            QLabel#sectionTitle {
                color: #e9fbff;
                font-size: 13px;
                font-weight: 800;
            }
            QLabel#fieldCaption {
                color: #7fa6ba;
                font-size: 11px;
            }
            QLabel#stepStatus {
                color: #9fc6d7;
                background: #061018;
                border: 1px solid #132f42;
                border-radius: 5px;
                padding: 8px;
            }
            QLabel#statusPill {
                color: #ffd27a;
                background: #1b1608;
                border: 1px solid #604b12;
                border-radius: 5px;
                padding: 7px 9px;
                font-weight: 700;
            }
            QLabel#statusPill[state="ok"] {
                color: #32ffc6;
                background: #06231f;
                border-color: #1e7f6e;
            }
            QLabel#statusPill[state="bad"] {
                color: #ff6d83;
                background: #270b12;
                border-color: #7a2432;
            }
            QLineEdit, QSpinBox, QDoubleSpinBox {
                color: #eaf9ff;
                background: #03101a;
                border: 1px solid #1b4d6b;
                border-radius: 4px;
                padding: 5px 28px 5px 7px;
                selection-background-color: #168bd0;
                min-height: 20px;
            }
            QSpinBox::up-button,
            QSpinBox::down-button,
            QDoubleSpinBox::up-button,
            QDoubleSpinBox::down-button {
                background: #082133;
                border-left: 1px solid #1b4d6b;
                width: 20px;
                subcontrol-origin: border;
            }
            QSpinBox::up-button,
            QDoubleSpinBox::up-button {
                subcontrol-position: top right;
                border-top-right-radius: 4px;
            }
            QSpinBox::down-button,
            QDoubleSpinBox::down-button {
                subcontrol-position: bottom right;
                border-bottom-right-radius: 4px;
            }
            QSpinBox::up-button:hover,
            QSpinBox::down-button:hover,
            QDoubleSpinBox::up-button:hover,
            QDoubleSpinBox::down-button:hover {
                background: #103a55;
            }
            QSpinBox::up-arrow,
            QDoubleSpinBox::up-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-bottom: 5px solid #d9f6ff;
                width: 0;
                height: 0;
            }
            QSpinBox::down-arrow,
            QDoubleSpinBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 5px solid #d9f6ff;
                width: 0;
                height: 0;
            }
            QCheckBox {
                color: #d7edf7;
                spacing: 8px;
                background: transparent;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
                border-radius: 3px;
                border: 1px solid #2c78a3;
                background: #03101a;
            }
            QCheckBox::indicator:checked {
                background: #168bd0;
                border-color: #38c5ff;
            }
            QPushButton {
                color: #d9f6ff;
                background: #0b2a3e;
                border: 1px solid #246488;
                border-radius: 5px;
                padding: 7px 8px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #103a55;
                border-color: #38a3d6;
            }
            QPushButton:disabled {
                color: #557285;
                background: #08151d;
                border-color: #123043;
            }
            QPushButton#primaryButton {
                color: #ffffff;
                background: #0878b9;
                border-color: #25a7e4;
            }
            QScrollBar:vertical {
                background: #061018;
                width: 10px;
                margin: 0;
                border: 0;
            }
            QScrollBar::handle:vertical {
                background: #1d5577;
                min-height: 28px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background: #2f7aa3;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
                background: transparent;
            }
            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: transparent;
            }
            """
        )
