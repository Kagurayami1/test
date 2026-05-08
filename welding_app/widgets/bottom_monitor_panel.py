from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from welding_app.widgets.log_panel import LogPanel


class BottomMonitorPanel(QWidget):
    def __init__(self, log_panel: LogPanel) -> None:
        super().__init__()
        self.setObjectName("bottomMonitor")
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("monitorTabs")
        self.log_panel = log_panel
        self._seed_logs()

        self.alarm_panel = QPlainTextEdit()
        self.alarm_panel.setObjectName("monitorText")
        self.alarm_panel.setReadOnly(True)
        self.alarm_panel.setPlainText("[WARN] 焊机电流波动\n[ERROR] 局部相机采图失败")

        self.io_detail_panel = QPlainTextEdit()
        self.io_detail_panel.setObjectName("monitorText")
        self.io_detail_panel.setReadOnly(True)
        self.io_detail_panel.setPlainText("IO状态明细\nDI_01  ON    机器人就绪\nDI_02  ON    焊机就绪\nDO_01  ON    保护气\nDO_05  ON    清枪允许")

        self.tabs.addTab(self.log_panel, "运行日志")
        self.tabs.addTab(self.alarm_panel, "报警信息")
        self.tabs.addTab(self.io_detail_panel, "IO状态")
        root.addWidget(self.tabs, stretch=1)

        io = QFrame()
        io.setObjectName("ioMonitorCard")
        io.setFixedWidth(430)
        io_layout = QVBoxLayout(io)
        io_layout.setContentsMargins(12, 9, 12, 10)
        io_layout.setSpacing(8)

        title_row = QHBoxLayout()
        title = QLabel("IO状态监控")
        title.setObjectName("sectionTitle")
        more = QPushButton("更多 >")
        more.setObjectName("moreButton")
        title_row.addWidget(title)
        title_row.addStretch(1)
        title_row.addWidget(more)
        io_layout.addLayout(title_row)

        io_layout.addWidget(self._build_io_group("输入信号", "DI", on={1, 4, 5}))
        io_layout.addWidget(self._build_io_group("输出信号", "DO", on={1, 2, 5}))
        io_layout.addStretch(1)
        root.addWidget(io)

    def _seed_logs(self) -> None:
        if self.log_panel.toPlainText().strip():
            return
        for level, message in [
            ("INFO", "系统启动完成"),
            ("INFO", "机器人连接成功"),
            ("INFO", "焊机连接成功"),
            ("WARN", "焊机电流波动"),
            ("ERROR", "局部相机采图失败"),
        ]:
            self.log_panel.append_log(message, level)

    def _build_io_group(self, title: str, prefix: str, *, on: set[int]) -> QWidget:
        group = QFrame()
        group.setObjectName("ioGroup")
        layout = QGridLayout(group)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setHorizontalSpacing(8)
        layout.setVerticalSpacing(5)

        group_title = QLabel(title)
        group_title.setObjectName("ioGroupTitle")
        layout.addWidget(group_title, 0, 0, 2, 1)

        for index in range(1, 9):
            lamp = QLabel()
            lamp.setObjectName("ioLampOn" if index in on else "ioLampOff")
            lamp.setFixedSize(12, 12)
            name = QLabel(f"{prefix}_{index:02d}")
            name.setObjectName("ioText")
            name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(lamp, 0, index, alignment=Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(name, 1, index, alignment=Qt.AlignmentFlag.AlignCenter)
            layout.setColumnStretch(index, 1)

        return group

    def append_alarm(self, message: str) -> None:
        self.alarm_panel.appendPlainText(message)
