from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QFrame, QLabel, QVBoxLayout, QWidget


class StatusMonitor(QWidget):
    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(8)

        title = QLabel("状态监控")
        title.setStyleSheet("font-size:13px; font-weight:650; color:#f1f7fd;")
        root.addWidget(title)

        self.robot_state = self._make_value("未加载")
        self.peripheral_state = self._make_value("检测中…", accent="#c9b86a")
        self.controller_state = self._make_value("就绪")
        self.tcp_state = self._make_value("0.000, 0.000, 0.000")
        self.program_state = self._make_value("未运行")
        self.alarm_state = self._make_value("无报警", accent="#38d39f")

        form_box = QFrame()
        form_box.setObjectName("monitorCard")
        form = QFormLayout(form_box)
        form.setContentsMargins(10, 8, 10, 8)
        form.setSpacing(7)
        form.addRow("机器人", self.robot_state)
        form.addRow("外设SDK", self.peripheral_state)
        form.addRow("控制器", self.controller_state)
        form.addRow("TCP", self.tcp_state)
        form.addRow("程序", self.program_state)
        form.addRow("报警", self.alarm_state)
        root.addWidget(form_box)
        root.addStretch(1)

    def _make_value(self, text: str, *, accent: str = "#dce6ef") -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color:{accent}; font-weight:600;")
        label.setMinimumWidth(130)
        return label

    def set_robot(self, model_key: str) -> None:
        self.robot_state.setText(model_key)
        self.controller_state.setText("仿真在线")

    def set_peripheral_sdk_summary(self, text: str, *, ok: bool | None) -> None:
        """ok=None 表示检测中；True/False 为外设链路是否双通。"""
        self.peripheral_state.setText(text)
        if ok is None:
            accent = "#c9b86a"
        elif ok:
            accent = "#38d39f"
        else:
            accent = "#ff7373"
        self.peripheral_state.setStyleSheet(f"color:{accent}; font-weight:600;")

    def set_tcp_text(self, text: str) -> None:
        self.tcp_state.setText(text)

    def set_program(self, text: str) -> None:
        self.program_state.setText(text)

    def set_alarm(self, text: str, *, is_alarm: bool = False) -> None:
        color = "#ff7373" if is_alarm else "#38d39f"
        self.alarm_state.setText(text)
        self.alarm_state.setStyleSheet(f"color:{color}; font-weight:600;")
