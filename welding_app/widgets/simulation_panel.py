from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from welding_app.views.geometry_view import GeometryView
from welding_app.views.simulation_view import SimulationView


class SystemStateOverlay(QFrame):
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

        for name, value, state in [
            ("机器人", "正常", "ok"),
            ("焊机", "正常", "ok"),
            ("全局相机", "正常", "ok"),
            ("局部相机", "正常", "ok"),
            ("清枪装置", "就绪", "ok"),
            ("气动保护盖", "关闭", "ok"),
        ]:
            layout.addWidget(self._state_row(name, value, state))

    def _state_row(self, name: str, value: str, state: str) -> QWidget:
        row = QWidget()
        row.setObjectName("overlayStateRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(10, 6, 10, 6)
        label = QLabel(name)
        label.setObjectName("stateName")
        value_label = QLabel(value)
        value_label.setObjectName({
            "ok": "stateValueOk",
            "warn": "stateValueWarn",
            "error": "stateValueError",
        }.get(state, "stateValueOk"))
        layout.addWidget(label)
        layout.addStretch(1)
        layout.addWidget(value_label)
        return row


class TcpTelemetryOverlay(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("tcpTelemetryOverlay")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(8)

        for name, value in [
            ("TCP X", "1234.567"),
            ("Y", "234.567"),
            ("Z", "345.678"),
            ("Rx", "180.00"),
            ("Ry", "0.00"),
            ("Rz", "90.00"),
            ("电流", "220 A"),
            ("电压", "24.0 V"),
        ]:
            item = QLabel(f"{name}: {value}")
            item.setObjectName("tcpValue")
            layout.addWidget(item)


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

    def show_simulation(self) -> None:
        self.stack.setCurrentIndex(0)

    def show_geometry(self) -> None:
        self.stack.setCurrentIndex(1)
