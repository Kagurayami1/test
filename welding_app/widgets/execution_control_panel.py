from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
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
        box.setMinimumHeight(76)
        layout = QHBoxLayout(box)
        layout.setContentsMargins(10, 14, 10, 10)
        layout.setSpacing(7)
        self.robot_combo = QComboBox()
        self.robot_combo.addItems(list(AVAILABLE_MODELS.keys()))
        load_btn = QPushButton("加载")
        load_btn.clicked.connect(lambda: self.loadRobotRequested.emit(self.robot_combo.currentText()))
        reset_btn = QPushButton("复位")
        reset_btn.clicked.connect(self.resetRequested.emit)
        layout.addWidget(self.robot_combo, stretch=1)
        layout.addWidget(load_btn)
        layout.addWidget(reset_btn)
        return box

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
