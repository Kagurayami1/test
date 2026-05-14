from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from welding_app.backend.simulation.interactive_arm_demo import AVAILABLE_MODELS


class ExecutionControlPanel(QWidget):
    loadRobotRequested = Signal(str)
    resetRequested = Signal()
    pauseRequested = Signal(bool)
    simulateRequested = Signal()
    jointMirrorToSimChanged = Signal(bool)
    tcpMirrorToSimChanged = Signal(bool)
    simJointMoveDegRequested = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("industrialPanel")
        self._paused = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(9)

        title = QLabel("执行控制")
        title.setObjectName("sectionTitle")
        root.addWidget(title)

        root.addWidget(self._build_control_buttons())
        root.addWidget(self._build_process_params())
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
        start_btn.clicked.connect(lambda: self.set_status("任务执行中"))

        pause_btn = QPushButton("暂停")
        pause_btn.setObjectName("controlPauseButton")
        pause_btn.clicked.connect(self._pause)

        continue_btn = QPushButton("继续")
        continue_btn.setObjectName("controlContinueButton")
        continue_btn.clicked.connect(self._resume)

        stop_btn = QPushButton("停止")
        stop_btn.setObjectName("controlStopButton")
        stop_btn.clicked.connect(self._stop)

        simulate_btn = QPushButton("仿真运行")
        simulate_btn.setObjectName("controlSimButton")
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

    def _build_process_params(self) -> QGroupBox:
        box = QGroupBox("工艺参数")
        box.setMinimumHeight(158)
        form = QFormLayout(box)
        form.setContentsMargins(10, 14, 10, 10)
        form.setSpacing(8)
        self.current_spin = QSpinBox()
        self.current_spin.setRange(20, 500)
        self.current_spin.setValue(220)
        self.voltage_spin = QDoubleSpinBox()
        self.voltage_spin.setRange(10.0, 45.0)
        self.voltage_spin.setDecimals(1)
        self.voltage_spin.setValue(24.0)
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.1, 30.0)
        self.speed_spin.setDecimals(1)
        self.speed_spin.setValue(8.0)
        self.weave_freq_spin = QDoubleSpinBox()
        self.weave_freq_spin.setRange(0.0, 10.0)
        self.weave_freq_spin.setDecimals(1)
        self.weave_freq_spin.setValue(2.0)
        form.addRow("起弧电流", self.current_spin)
        form.addRow("起弧电压", self.voltage_spin)
        form.addRow("焊接速度", self.speed_spin)
        form.addRow("摆焊频率", self.weave_freq_spin)
        return box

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
            "建议仿真选用与实机一致的机型（如 jaka_A5）。"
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
