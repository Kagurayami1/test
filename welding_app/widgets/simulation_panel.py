from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from welding_app.backend.hardware.status_probe import HardwareProbeBundle
from welding_app.views.geometry_view import GeometryView
from welding_app.views.simulation_view import SimulationView


class SystemStateOverlay(QFrame):
    """左上系统状态：外设 SDK 与生产子系统占位行。"""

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
            ("bus", "设备链路", "检测中…", "warn"),
            ("robot_sdk", "机器人SDK", "—", "warn"),
            ("camera_sdk", "全局相机SDK", "—", "warn"),
            ("welder", "焊机", "未接入", "warn"),
            ("local_cam", "局部相机", "未接入", "warn"),
            ("torch_clean", "清枪装置", "未接入", "warn"),
            ("shutter", "气动保护盖", "—", "warn"),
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
        }.get(state, "stateValueWarn")
        value_label.setObjectName(obj)

    def apply_hardware_probe(self, bundle: HardwareProbeBundle) -> None:
        """根据短连接探测结果刷新 SDK 三行。"""
        bus_state = "ok" if bundle.bus_ok else "error"
        self._set_row("bus", "正常" if bundle.bus_ok else "异常", bus_state, "")

        r_ok = bundle.robot.ok
        self._set_row(
            "robot_sdk",
            "正常" if r_ok else "异常",
            "ok" if r_ok else "error",
            bundle.robot.detail,
        )
        c_ok = bundle.camera.ok
        self._set_row(
            "camera_sdk",
            "正常" if c_ok else "异常",
            "ok" if c_ok else "error",
            bundle.camera.detail,
        )

    def _set_row(self, key: str, text: str, state: str, tooltip: str) -> None:
        lab = self._value_labels.get(key)
        if lab is None:
            return
        lab.setText(text)
        self._set_value_style(lab, state)
        lab.setToolTip(tooltip[:512] if tooltip else "")


class TcpTelemetryOverlay(QFrame):
    """右下：实机 TCP（由 ``RealRobotTcpPollThread`` 推送）；焊参未接入时显示占位。"""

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
        tcp_title = QLabel("TCP")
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
            value_label.setToolTip("实机节卡 TCP：位置 mm，姿态 °（与 SDK get_actual_tcp_position 一致）")
            # 130 左右即可保证 \"-1234.567 mm\" 这类完整显示，同时整体不至于太宽
            value_label.setMinimumWidth(130)
            self._value_labels[key] = value_label
            base_col = col_block * 2
            layout.addWidget(name_label, row, base_col)
            layout.addWidget(value_label, row, base_col + 1)

    def set_real_tcp_mm_deg(
        self,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        rx_deg: float,
        ry_deg: float,
        rz_deg: float,
    ) -> None:
        self._value_labels["x"].setText(f"{x_mm:.3f} mm")
        self._value_labels["y"].setText(f"{y_mm:.3f} mm")
        self._value_labels["z"].setText(f"{z_mm:.3f} mm")
        self._value_labels["rx"].setText(f"{rx_deg:.2f}°")
        self._value_labels["ry"].setText(f"{ry_deg:.2f}°")
        self._value_labels["rz"].setText(f"{rz_deg:.2f}°")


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
    def __init__(self, sim_view: SimulationView, geometry_view: GeometryView) -> None:
        super().__init__()
        self.setObjectName("canvasPanel")
        self.sim_view = sim_view
        self.geometry_view = geometry_view
        self.robot_status = ""
        self.scene_status = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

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

    def set_robot_loaded(self, model_key: str) -> None:
        self.robot_status = model_key
        self.scene_status = "仿真就绪"

    def set_scene_status(self, text: str) -> None:
        self.scene_status = text

    def apply_hardware_probe(self, bundle: HardwareProbeBundle) -> None:
        self.system_state_overlay.apply_hardware_probe(bundle)

    def show_simulation(self) -> None:
        self.stack.setCurrentIndex(0)

    def show_geometry(self) -> None:
        self.stack.setCurrentIndex(1)
