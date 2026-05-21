from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from welding_app.backend.simulation.interactive_arm_demo import AVAILABLE_MODELS
from welding_app.config import DEFAULT_SIM_MODEL_KEY, PROJECT_ROOT
from welding_app.widgets.icon_utils import themed_svg_icon


class ExecutionControlPanel(QWidget):
    BUTTON_ICON_SIZE = QSize(16, 16)

    loadRobotRequested = Signal(str)
    resetRequested = Signal()
    pauseRequested = Signal(bool)
    simulateRequested = Signal()
    jointMirrorToSimChanged = Signal(bool)
    tcpMirrorToSimChanged = Signal(bool)
    simJointMoveDegRequested = Signal(object)
    cameraCaptureRequested = Signal(bool)
    openPointCloudViewRequested = Signal()
    clearSimulationPointCloudRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("industrialPanel")
        self._paused = False
        self._icon_dir = PROJECT_ROOT / "resources" / "icons"

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(9)

        title = QLabel("执行控制")
        title.setObjectName("sectionTitle")
        root.addWidget(title)

        root.addWidget(self._build_control_buttons())
        root.addWidget(self._build_camera_controls())
        root.addWidget(self._build_robot_loader())
        root.addWidget(self._build_robot_joint_test())
        root.addStretch(1)

        self.status_label = QLabel("当前状态：等待任务")
        self.status_label.setObjectName("sectionSubTitle")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

    def _build_control_buttons(self) -> QGroupBox:
        box = QGroupBox("执行控制")
        box.setFixedHeight(222)
        layout = QVBoxLayout(box)
        layout.setContentsMargins(10, 20, 10, 12)
        layout.setSpacing(12)

        start_btn = QPushButton("开始任务")
        start_btn.setObjectName("controlStartButton")
        self._set_button_icon(start_btn, "开始任务.svg")
        start_btn.clicked.connect(lambda: self.set_status("任务执行中"))

        pause_btn = QPushButton("暂停")
        pause_btn.setObjectName("controlPauseButton")
        self._set_button_icon(pause_btn, "暂停.svg")
        pause_btn.clicked.connect(self._pause)

        continue_btn = QPushButton("继续")
        continue_btn.setObjectName("controlContinueButton")
        self._set_button_icon(continue_btn, "继续.svg")
        continue_btn.clicked.connect(self._resume)

        stop_btn = QPushButton("停止")
        stop_btn.setObjectName("controlStopButton")
        self._set_button_icon(stop_btn, "停止.svg")
        stop_btn.clicked.connect(self._stop)

        simulate_btn = QPushButton("仿真运行")
        simulate_btn.setObjectName("controlSimButton")
        self._set_button_icon(simulate_btn, "仿真运行.svg")
        simulate_btn.clicked.connect(self.simulateRequested.emit)

        for button in [start_btn, pause_btn, continue_btn, stop_btn, simulate_btn]:
            button.setMinimumHeight(38)
            button.setMaximumHeight(38)

        row_1 = QHBoxLayout()
        row_1.setContentsMargins(0, 0, 0, 0)
        row_1.addWidget(start_btn)

        row_2 = QHBoxLayout()
        row_2.setContentsMargins(0, 0, 0, 0)
        row_2.setSpacing(12)
        row_2.addWidget(pause_btn)
        row_2.addWidget(continue_btn)

        row_3 = QHBoxLayout()
        row_3.setContentsMargins(0, 0, 0, 0)
        row_3.setSpacing(12)
        row_3.addWidget(stop_btn)
        row_3.addWidget(simulate_btn)

        layout.addLayout(row_1)
        layout.addLayout(row_2)
        layout.addLayout(row_3)
        return box

    def _set_button_icon(self, button: QPushButton, icon_name: str) -> None:
        icon_path: Path = self._icon_dir / icon_name
        if icon_path.exists():
            button.setIcon(themed_svg_icon(icon_path, self.BUTTON_ICON_SIZE))
            button.setIconSize(self.BUTTON_ICON_SIZE)

    def _build_camera_controls(self) -> QGroupBox:
        box = QGroupBox("相机控制")
        box.setMinimumHeight(178)
        layout = QVBoxLayout(box)
        layout.setContentsMargins(10, 14, 10, 10)
        layout.setSpacing(10)

        self.capture_btn = QPushButton("拍照并保存点云")
        self.capture_btn.setObjectName("primaryButton")
        self.capture_btn.setMinimumHeight(38)
        self._set_button_icon(self.capture_btn, "拍照.svg")
        self.capture_btn.setToolTip(
            "调用已连接的全局相机采集一帧点云，覆盖保存为 "
            "runtime/captured_point_clouds/global_camera_capture.pcd；"
            "不切换中间视图（勾选叠加时更新仿真显示）。"
        )
        self.capture_btn.clicked.connect(lambda: self.cameraCaptureRequested.emit(False))

        self.open_cloud_btn = QPushButton("打开点云视图")
        self.open_cloud_btn.setObjectName("ghostButton")
        self.open_cloud_btn.setMinimumHeight(34)
        self.open_cloud_btn.setToolTip(
            "切换到中间区域的点云视图，并加载最近一次保存的 global_camera_capture.pcd。"
        )
        self.open_cloud_btn.clicked.connect(self.openPointCloudViewRequested.emit)

        self.overlay_cloud_check = QCheckBox("叠加到仿真坐标系")
        self.overlay_cloud_check.setChecked(True)
        self.overlay_cloud_check.setToolTip(
            "拍照后使用手眼矩阵和当前机器人 TCP 位姿，将相机点云转换到 MuJoCo 仿真坐标系。"
        )

        self.clear_overlay_btn = QPushButton("清除仿真点云")
        self.clear_overlay_btn.setObjectName("ghostButton")
        self.clear_overlay_btn.setMinimumHeight(30)
        self.clear_overlay_btn.clicked.connect(self.clearSimulationPointCloudRequested.emit)

        layout.addWidget(self.capture_btn)
        layout.addWidget(self.open_cloud_btn)
        layout.addWidget(self.overlay_cloud_check)
        layout.addWidget(self.clear_overlay_btn)
        return box

    def simulation_point_cloud_overlay_enabled(self) -> bool:
        return self.overlay_cloud_check.isChecked()

    def set_camera_capture_busy(self, busy: bool) -> None:
        self.capture_btn.setEnabled(not busy)
        if busy:
            self.capture_btn.setText("采集中…")
        else:
            self.capture_btn.setText("拍照并保存点云")

    def set_camera_connected(self, connected: bool) -> None:
        if connected:
            self.capture_btn.setToolTip(
                "调用已连接的全局相机采集一帧点云，覆盖保存为 "
                "runtime/captured_point_clouds/global_camera_capture.pcd。"
            )
        else:
            self.capture_btn.setToolTip("请先在「设备管理」连接全局相机（VSensor）后再拍照。")

    def _build_robot_loader(self) -> QGroupBox:
        box = QGroupBox("仿真模型")
        box.setMinimumHeight(132)
        root = QVBoxLayout(box)
        root.setContentsMargins(10, 14, 10, 10)
        root.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(7)
        self.robot_combo = QComboBox()
        self.robot_combo.addItems(list(AVAILABLE_MODELS.keys()))
        default_idx = self.robot_combo.findText(DEFAULT_SIM_MODEL_KEY)
        if default_idx >= 0:
            self.robot_combo.setCurrentIndex(default_idx)
        load_btn = QPushButton("加载")
        load_btn.clicked.connect(lambda: self.loadRobotRequested.emit(self.robot_combo.currentText()))
        reset_btn = QPushButton("复位")
        reset_btn.clicked.connect(self.resetRequested.emit)
        row.addWidget(self.robot_combo, stretch=1)
        row.addWidget(load_btn)
        row.addWidget(reset_btn)
        root.addLayout(row)
        self.joint_mirror_check = QCheckBox("实机关节同步到仿真")
        self.joint_mirror_check.setToolTip(
            "用实机各轴角度驱动当前 MuJoCo 模型（节卡 jkrc 等支持关节读回的后端）。"
            "建议仿真选用与实机一致的机型（如 jaka_A5_rvbust）。"
        )
        self.joint_mirror_check.toggled.connect(self._on_joint_mirror_toggled)
        root.addWidget(self.joint_mirror_check)
        self.tcp_mirror_check = QCheckBox("实机 TCP 同步到仿真")
        self.tcp_mirror_check.setToolTip(
            "用实机末端位姿经 MuJoCo IK 驱动仿真；与「实机关节同步」二选一。\n"
            "勾选后会先短时自动做关节镜像，待仿真关节与实机读回对齐后再切换为 TCP 驱动（更易收敛）。\n"
            "模型需含 attachment_site；有 scipy 且自由度≥6 时做 6D 位姿，否则仅跟踪位置。"
        )
        self.tcp_mirror_check.toggled.connect(self._on_tcp_mirror_toggled)
        root.addWidget(self.tcp_mirror_check)
        return box

    def _build_robot_joint_test(self) -> QGroupBox:
        box = QGroupBox("仿真关节测试")
        box.setToolTip(
            "仅驱动左侧 MuJoCo：将 6 轴目标角（度）写入模型并切到手动场景。\n"
            "成功后自动暂停仿真步进以固定姿态（无 mj_step）；点「继续」恢复动力学。\n"
            "若已勾选「实机关节同步」或「实机 TCP 同步」，本操作会自动关闭对应同步。\n"
            "请先加载机械臂模型；7 轴模型仅改前 6 轴。"
        )
        layout = QVBoxLayout(box)
        layout.setContentsMargins(10, 14, 10, 10)
        layout.setSpacing(8)
        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        self.joint_test_spins: list[QDoubleSpinBox] = []
        for i in range(6):
            row = i // 2
            col_base = (i % 2) * 2
            lab = QLabel(f"J{i + 1}°")
            lab.setObjectName("sectionSubTitle")
            sp = QDoubleSpinBox()
            sp.setRange(-360.0, 360.0)
            sp.setDecimals(3)
            sp.setValue(0.0)
            sp.setAccelerated(True)
            sp.setMinimumWidth(88)
            self.joint_test_spins.append(sp)
            grid.addWidget(lab, row, col_base)
            grid.addWidget(sp, row, col_base + 1)
        layout.addLayout(grid)
        move_btn = QPushButton("关节运动到该点 (仿真)")
        move_btn.setObjectName("controlSimButton")
        move_btn.clicked.connect(self._on_robot_joint_move_clicked)
        layout.addWidget(move_btn)
        return box

    def _on_robot_joint_move_clicked(self) -> None:
        deg = tuple(float(self.joint_test_spins[i].value()) for i in range(6))
        self.simJointMoveDegRequested.emit(deg)

    def _on_joint_mirror_toggled(self, checked: bool) -> None:
        if checked:
            self.tcp_mirror_check.blockSignals(True)
            self.tcp_mirror_check.setChecked(False)
            self.tcp_mirror_check.blockSignals(False)
            self.tcpMirrorToSimChanged.emit(False)
        self.jointMirrorToSimChanged.emit(checked)

    def _on_tcp_mirror_toggled(self, checked: bool) -> None:
        if checked:
            self.joint_mirror_check.blockSignals(True)
            self.joint_mirror_check.setChecked(False)
            self.joint_mirror_check.blockSignals(False)
            self.jointMirrorToSimChanged.emit(False)
        self.tcpMirrorToSimChanged.emit(checked)

    def reflect_simulation_paused(self, paused: bool) -> None:
        """与仿真内核暂停状态对齐（例如关节测试后自动暂停）。"""
        self._paused = paused

    def _pause(self) -> None:
        self._paused = True
        self.pauseRequested.emit(True)
        self.set_status("任务已暂停")

    def _resume(self) -> None:
        self._paused = False
        self.pauseRequested.emit(False)
        self.set_status("任务继续执行")

    def _stop(self) -> None:
        self.pauseRequested.emit(True)
        self.set_status("任务已停止")

    def set_status(self, text: str) -> None:
        self.status_label.setText(f"当前状态：{text}")
