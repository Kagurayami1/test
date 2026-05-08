from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from welding_app.views.geometry_view import GeometryView
from welding_app.views.simulation_view import SimulationView


class StatusCard(QFrame):
    def __init__(self, title: str, value: str) -> None:
        super().__init__()
        self.setObjectName("statusCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(3)
        title_label = QLabel(title)
        title_label.setObjectName("statusCardTitle")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("statusCardValue")
        layout.addWidget(title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class SimulationPanel(QWidget):
    loadDefaultRobotRequested = Signal()
    tcpTrajectoryRequested = Signal()

    def __init__(self, sim_view: SimulationView, geometry_view: GeometryView) -> None:
        super().__init__()
        self.setObjectName("canvasPanel")
        self.sim_view = sim_view
        self.geometry_view = geometry_view

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(6)
        self.robot_card = StatusCard("机器人", "在线")
        self.welder_card = StatusCard("焊机", "待机")
        self.global_camera_card = StatusCard("全局相机", "在线")
        self.local_camera_card = StatusCard("局部相机", "在线")
        self.task_card = StatusCard("任务状态", "执行中")
        for card in [
            self.robot_card,
            self.welder_card,
            self.global_camera_card,
            self.local_camera_card,
            self.task_card,
        ]:
            header.addWidget(card)
        root.addLayout(header)

        canvas_row = QHBoxLayout()
        canvas_row.setSpacing(6)
        self.stack = QStackedWidget()
        self.stack.setObjectName("viewportStack")
        self.stack.addWidget(self._wrap_viewport(self.sim_view))
        self.stack.addWidget(self.geometry_view)
        canvas_row.addWidget(self.stack, stretch=1)

        tools = QFrame()
        tools.setObjectName("viewportTools")
        tools_layout = QVBoxLayout(tools)
        tools_layout.setContentsMargins(4, 6, 4, 6)
        tools_layout.setSpacing(6)
        for text in ["复位", "主页", "放大", "缩小", "图层"]:
            btn = QPushButton(text)
            btn.setObjectName("miniToolButton")
            tools_layout.addWidget(btn)
        tools_layout.addStretch(1)
        canvas_row.addWidget(tools)
        root.addLayout(canvas_row, stretch=1)

        footer = QFrame()
        footer.setObjectName("tcpFooter")
        footer_layout = QGridLayout(footer)
        footer_layout.setContentsMargins(10, 7, 10, 7)
        footer_layout.setHorizontalSpacing(14)
        footer_layout.setVerticalSpacing(4)
        values = [
            ("TCP X", "1234.567"),
            ("Y", "234.567"),
            ("Z", "345.678"),
            ("Rx", "180.00"),
            ("Ry", "0.00"),
            ("Rz", "90.00"),
            ("电流", "220 A"),
            ("电压", "24.0 V"),
        ]
        for col, (name, value) in enumerate(values):
            item = QLabel(f"{name}：{value}")
            item.setObjectName("tcpValue")
            footer_layout.addWidget(item, 0, col)
        root.addWidget(footer)

    def _wrap_viewport(self, widget: QWidget) -> QWidget:
        shell = QFrame()
        shell.setObjectName("simulationViewport")
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(widget)
        return shell

    def set_robot_loaded(self, model_key: str) -> None:
        self.robot_card.set_value(model_key)
        self.task_card.set_value("仿真就绪")

    def set_scene_status(self, text: str) -> None:
        self.task_card.set_value(text)

    def show_simulation(self) -> None:
        self.stack.setCurrentIndex(0)

    def show_geometry(self) -> None:
        self.stack.setCurrentIndex(1)
