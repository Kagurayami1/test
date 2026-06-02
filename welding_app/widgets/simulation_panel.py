from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from welding_app.views.geometry_view import GeometryView
from welding_app.views.simulation_view import SimulationView
from welding_app.view_models.system_status import SystemStatusViewModel

# 焊机未接入前右下叠层展示的静态焊参（与参数设置页默认量级一致）
_STATIC_WELD_CURRENT_A = 220
_STATIC_WELD_VOLTAGE_V = 23.5


class SystemStateOverlay(QFrame):
    """左上系统状态：只显示系统状态，不关心具体硬件后端实现。"""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("systemStateOverlay")
        self.setFixedWidth(270)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(7)

        title = QLabel("系统状态")
        title.setObjectName("overlayTitle")
        layout.addWidget(title)

        self._value_labels: dict[str, QLabel] = {}
        for key, name, value, state in [
            ("bus", "设备连接", "检测中…", "muted"),
            ("robot", "机器人", "—", "muted"),
            ("camera", "相机", "—", "muted"),
            ("welder", "焊机", "未接入", "error"),
            ("local_cam", "局部相机", "未接入", "error"),
            ("torch_clean", "清枪装置", "未接入", "error"),
            ("shutter", "气动保护盖", "—", "muted"),
        ]:
            row, vlabel = self._state_row(name, value, state)
            self._value_labels[key] = vlabel
            layout.addWidget(row)

    def _state_row(self, name: str, value: str, state: str) -> tuple[QWidget, QLabel]:
        row = QWidget()
        row.setObjectName("overlayStateRow")
        h = QHBoxLayout(row)
        h.setContentsMargins(10, 6, 10, 6)
        label = QLabel(name)
        label.setObjectName("stateName")
        value_label = QLabel(value)
        self._set_value_style(value_label, state)
        h.addWidget(label)
        h.addStretch(1)
        h.addWidget(value_label)
        return row, value_label

    @staticmethod
    def _set_value_style(value_label: QLabel, state: str) -> None:
        obj = {
            "ok": "stateValueOk",
            "warn": "stateValueWarn",
            "error": "stateValueError",
            "muted": "stateValueMuted",
        }.get(state, "stateValueMuted")
        value_label.setObjectName(obj)
        style = value_label.style()
        style.unpolish(value_label)
        style.polish(value_label)

    def apply_status(self, status: SystemStatusViewModel) -> None:
        for item in status.items:
            self._set_row(item.key, item.value, item.state, item.tooltip)

    def _set_row(self, key: str, text: str, state: str, tooltip: str) -> None:
        lab = self._value_labels.get(key)
        if lab is None:
            return
        lab.setText(text)
        self._set_value_style(lab, state)
        lab.setToolTip(tooltip[:512] if tooltip else "")


class TcpTelemetryOverlay(QFrame):
    """右下：实机 TCP（由 ``RealRobotTcpPollThread`` 推送）；电流电压暂为静态展示。"""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("tcpTelemetryOverlay")
        # 右下叠层必须有一定宽度，否则 label 会被裁切；420 在常见分辨率下足够显示完整数值
        self.setMinimumWidth(420)
        self.setSizePolicy(QSizePolicy.Policy.MinimumExpanding, QSizePolicy.Policy.Fixed)

        layout = QGridLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setHorizontalSpacing(10)
        layout.setVerticalSpacing(4)
        # 0/2 为字段名列（紧凑），1/3 为数值列（可伸展）
        layout.setColumnStretch(0, 0)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(2, 0)
        layout.setColumnStretch(3, 1)

        self._value_labels = {}

        # 第一列标题: TCP
        tcp_title = QLabel("TCP 位姿")
        tcp_title.setObjectName("tcpValue")
        layout.addWidget(tcp_title, 0, 0)

        fields = [
            ("x", "X"),
            ("y", "Y"),
            ("z", "Z"),
            ("rx", "Rx"),
            ("ry", "Ry"),
            ("rz", "Rz"),
            ("current", "电流"),
            ("voltage", "电压"),
        ]
        for idx, (key, name) in enumerate(fields):
            row, col_block = divmod(idx, 2)
            row += 1  # 第0行留给 TCP 标题
            name_label = QLabel(f"{name}:")
            name_label.setObjectName("tcpValue")
            value_label = QLabel("—")
            value_label.setObjectName("tcpValue")
            # 130 左右即可保证 \"-1234.567 mm\" 这类完整显示，同时整体不至于太宽
            value_label.setMinimumWidth(130)
            self._value_labels[key] = value_label
            base_col = col_block * 2
            layout.addWidget(name_label, row, base_col)
            layout.addWidget(value_label, row, base_col + 1)

        self._value_labels["current"].setText(f"{_STATIC_WELD_CURRENT_A} A")
        self._value_labels["voltage"].setText(f"{_STATIC_WELD_VOLTAGE_V:.1f} V")
        self._value_labels["current"].setToolTip("焊机未接入，当前为演示静态值。")
        self._value_labels["voltage"].setToolTip("焊机未接入，当前为演示静态值。")

    def set_real_tcp_mm_deg(
        self,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        rx_deg: float,
        ry_deg: float,
        rz_deg: float,
    ) -> None:
        tip = "当前仿真画面使用的机器人末端位置与姿态。"
        self._value_labels["x"].setText(f"{x_mm:.3f} mm")
        self._value_labels["y"].setText(f"{y_mm:.3f} mm")
        self._value_labels["z"].setText(f"{z_mm:.3f} mm")
        self._value_labels["rx"].setText(f"{rx_deg:.2f}°")
        self._value_labels["ry"].setText(f"{ry_deg:.2f}°")
        self._value_labels["rz"].setText(f"{rz_deg:.2f}°")
        for key in ("x", "y", "z", "rx", "ry", "rz"):
            self._value_labels[key].setToolTip(tip)


class ViewportShell(QFrame):
    def __init__(
        self,
        viewport: QWidget,
        top_left_overlay: QWidget | None = None,
        bottom_right_overlay: QWidget | None = None,
    ) -> None:
        super().__init__()
        self.setObjectName("simulationViewport")
        self.top_left_overlay = top_left_overlay
        self.bottom_right_overlay = bottom_right_overlay

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(viewport)

        for overlay in [self.top_left_overlay, self.bottom_right_overlay]:
            if overlay is not None:
                overlay.setParent(self)
                overlay.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        margin = 12
        if self.top_left_overlay is not None:
            width = min(270, max(220, self.width() - margin * 2))
            self.top_left_overlay.setFixedWidth(width)
            height = self.top_left_overlay.sizeHint().height()
            self.top_left_overlay.setGeometry(margin, margin, width, height)
            self.top_left_overlay.raise_()
        if self.bottom_right_overlay is not None:
            hint = self.bottom_right_overlay.sizeHint()
            width = min(hint.width(), max(260, self.width() - margin * 2))
            height = hint.height()
            x = max(margin, self.width() - width - margin)
            y = max(margin, self.height() - height - margin)
            self.bottom_right_overlay.setGeometry(x, y, width, height)
            self.bottom_right_overlay.raise_()


class SimulationPanel(QWidget):
    loadRegisteredWorkpieceRequested = Signal()
    clearRegisteredWorkpieceRequested = Signal()

    def __init__(self, sim_view: SimulationView, geometry_view: GeometryView) -> None:
        super().__init__()
        self.setObjectName("canvasPanel")
        self.sim_view = sim_view
        self.geometry_view = geometry_view
        self.robot_status = ""
        self.scene_status = ""
        self._execution_page_active = True
        self._window_active = True

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        switch_bar = QFrame()
        switch_bar.setObjectName("viewSwitchBar")
        switch_layout = QHBoxLayout(switch_bar)
        switch_layout.setContentsMargins(0, 0, 0, 0)
        switch_layout.setSpacing(6)
        self.simulation_view_button = self._make_view_switch_button("仿真", checked=True)
        self.geometry_view_button = self._make_view_switch_button("点云")
        self._view_button_group = QButtonGroup(self)
        self._view_button_group.setExclusive(True)
        self._view_button_group.addButton(self.simulation_view_button, 0)
        self._view_button_group.addButton(self.geometry_view_button, 1)
        self._view_button_group.idClicked.connect(self._on_view_switch_clicked)
        switch_layout.addWidget(self.simulation_view_button)
        switch_layout.addWidget(self.geometry_view_button)
        self.load_registered_workpiece_button = self._make_view_switch_button("加载配准工件")
        self.load_registered_workpiece_button.setCheckable(False)
        self.clear_registered_workpiece_button = self._make_view_switch_button("清除配准工件")
        self.clear_registered_workpiece_button.setCheckable(False)
        self.load_registered_workpiece_button.clicked.connect(self.loadRegisteredWorkpieceRequested)
        self.clear_registered_workpiece_button.clicked.connect(self.clearRegisteredWorkpieceRequested)
        switch_layout.addWidget(self.load_registered_workpiece_button)
        switch_layout.addWidget(self.clear_registered_workpiece_button)
        switch_layout.addStretch(1)
        root.addWidget(switch_bar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("viewportStack")
        self.system_state_overlay = SystemStateOverlay()
        self.tcp_telemetry_overlay = TcpTelemetryOverlay()
        self.stack.addWidget(
            ViewportShell(
                self.sim_view,
                self.system_state_overlay,
                self.tcp_telemetry_overlay,
            )
        )
        self.stack.addWidget(self.geometry_view)
        root.addWidget(self.stack, stretch=1)

    @staticmethod
    def _make_view_switch_button(text: str, *, checked: bool = False) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("viewSwitchButton")
        button.setCheckable(True)
        button.setChecked(checked)
        button.setFixedHeight(28)
        return button

    def _on_view_switch_clicked(self, index: int) -> None:
        if index == 1:
            self.show_geometry()
        else:
            self.show_simulation()

    def set_robot_loaded(self, model_key: str) -> None:
        self.robot_status = model_key
        self.scene_status = "仿真就绪"

    def set_scene_status(self, text: str) -> None:
        self.scene_status = text

    def apply_system_status(self, status: SystemStatusViewModel) -> None:
        self.system_state_overlay.apply_status(status)

    def set_real_robot_joint_mirror_enabled(self, on: bool, *, log: bool = True) -> None:
        self.sim_view.set_real_robot_joint_mirror_enabled(on, log=log)

    def set_real_robot_tcp_mirror_enabled(self, on: bool, *, log: bool = True) -> None:
        self.sim_view.set_real_robot_tcp_mirror_enabled(on, log=log)

    def get_arm_joint_positions_radians(self) -> tuple[float, ...] | None:
        return self.sim_view.get_arm_joint_positions_radians()

    def apply_real_robot_joint_mirror(self, joints_rad: object) -> None:
        self.sim_view.apply_real_robot_joint_mirror(joints_rad)

    def apply_real_robot_tcp_pose_mm_rad(
        self,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        rx_rad: float,
        ry_rad: float,
        rz_rad: float,
    ) -> None:
        self.sim_view.apply_real_robot_tcp_pose_mm_rad(
            x_mm, y_mm, z_mm, rx_rad, ry_rad, rz_rad
        )

    def set_execution_page_active(self, active: bool) -> None:
        self._execution_page_active = bool(active)
        self._apply_viewport_rendering()

    def set_window_active(self, active: bool) -> None:
        self._window_active = bool(active)
        self._apply_viewport_rendering()

    def _apply_viewport_rendering(self) -> None:
        on_simulation_tab = self.stack.currentIndex() == 0
        enabled = self._execution_page_active and self._window_active and on_simulation_tab
        self.sim_view.set_viewport_rendering_enabled(enabled)

    def show_simulation(self) -> None:
        self.stack.setCurrentIndex(0)
        self.simulation_view_button.setChecked(True)
        self._apply_viewport_rendering()

    def show_geometry(self) -> None:
        self.stack.setCurrentIndex(1)
        self.geometry_view_button.setChecked(True)
        self._apply_viewport_rendering()
        if not self.geometry_view._plotter_ready:
            QTimer.singleShot(0, self.geometry_view.ensure_plotter_ready)
