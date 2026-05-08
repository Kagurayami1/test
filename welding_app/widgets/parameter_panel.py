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
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


class ParameterPanel(QWidget):
    loadRobotRequested = Signal(str)
    resetRequested = Signal()
    pauseRequested = Signal(bool)
    simulateRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(2, 2, 2, 2)
        root.setSpacing(10)

        tabs = QTabWidget()
        tabs.addTab(self._build_project_tab(), "项目")
        tabs.addTab(self._build_process_tab(), "工艺")
        tabs.addTab(self._build_motion_tab(), "运动")
        root.addWidget(tabs)

        self.status_label = QLabel("状态：等待加载机器人")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(
            "background:#0b1219; border:1px solid #253747; border-radius:6px;"
            "padding:8px 10px; color:#a9bdd0;"
        )
        root.addWidget(self.status_label)

    def _build_project_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        robot_box = QGroupBox("机器人单元")
        form = QFormLayout(robot_box)
        self.robot_combo = QComboBox()
        self.robot_combo.addItems(["ur5e", "panda", "kuka", "go2", "spot"])
        form.addRow("机器人模型", self.robot_combo)

        load_btn = QPushButton("加载机器人")
        load_btn.setObjectName("primaryButton")
        load_btn.clicked.connect(lambda: self.loadRobotRequested.emit(self.robot_combo.currentText()))
        form.addRow(load_btn)
        layout.addWidget(robot_box)

        cell_box = QGroupBox("工站信息")
        cell_form = QFormLayout(cell_box)
        cell_form.addRow("工位", QLabel("WELD-CELL-09"))
        cell_form.addRow("控制器", QLabel("Simulation / MuJoCo"))
        cell_form.addRow("坐标单位", QLabel("m / rad"))
        layout.addWidget(cell_box)
        layout.addStretch(1)
        return page

    def _build_process_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        weld_box = QGroupBox("焊接参数")
        form = QFormLayout(weld_box)
        self.current_spin = QSpinBox()
        self.current_spin.setRange(20, 500)
        self.current_spin.setValue(180)
        self.voltage_spin = QDoubleSpinBox()
        self.voltage_spin.setRange(10.0, 45.0)
        self.voltage_spin.setDecimals(1)
        self.voltage_spin.setValue(24.0)
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.1, 30.0)
        self.speed_spin.setDecimals(1)
        self.speed_spin.setValue(8.0)
        form.addRow("焊接电流 A", self.current_spin)
        form.addRow("焊接电压 V", self.voltage_spin)
        form.addRow("焊接速度 mm/s", self.speed_spin)
        layout.addWidget(weld_box)

        weave_box = QGroupBox("摆焊设置")
        weave_form = QFormLayout(weave_box)
        amp = QDoubleSpinBox()
        amp.setRange(0.0, 10.0)
        amp.setDecimals(1)
        amp.setValue(2.0)
        freq = QDoubleSpinBox()
        freq.setRange(0.0, 10.0)
        freq.setDecimals(1)
        freq.setValue(1.5)
        weave_form.addRow("摆幅 mm", amp)
        weave_form.addRow("频率 Hz", freq)
        layout.addWidget(weave_box)
        layout.addStretch(1)
        return page

    def _build_motion_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        motion_box = QGroupBox("仿真控制")
        box_layout = QVBoxLayout(motion_box)

        row = QHBoxLayout()
        self.pause_btn = QPushButton("暂停/继续")
        self.pause_btn.setCheckable(True)
        self.pause_btn.toggled.connect(self.pauseRequested.emit)
        reset_btn = QPushButton("复位")
        reset_btn.clicked.connect(self.resetRequested.emit)
        row.addWidget(self.pause_btn)
        row.addWidget(reset_btn)
        box_layout.addLayout(row)

        sim_btn = QPushButton("轨迹仿真")
        sim_btn.setObjectName("primaryButton")
        sim_btn.clicked.connect(self.simulateRequested.emit)
        box_layout.addWidget(sim_btn)

        layout.addWidget(motion_box)
        layout.addStretch(1)
        return page

    def set_status(self, text: str) -> None:
        self.status_label.setText(f"状态：{text}")
