from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class TopNavigationBar(QWidget):
    pageChanged = Signal(str)

    PAGES = [
        ("execution", "任务执行"),
        ("workpiece", "工件管理"),
        ("users", "用户管理"),
        ("reports", "生产报表"),
        ("settings", "参数设置"),
    ]

    def __init__(self, *, version: str = "V1.0.0") -> None:
        super().__init__()
        self.setObjectName("topNavigationBar")
        self.version = version
        self._buttons: dict[str, QPushButton] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        title_row = QWidget()
        title_row.setObjectName("titleRow")
        title_layout = QHBoxLayout(title_row)
        title_layout.setContentsMargins(10, 3, 10, 2)
        title_layout.setSpacing(10)
        title = QLabel("工业机器人焊接执行控制软件")
        title.setObjectName("appTitle")
        title_layout.addWidget(title)
        title_layout.addStretch(1)
        self.user_label = QLabel("当前用户：admin")
        self.user_label.setObjectName("topMeta")
        self.status_label = QLabel("软件状态：运行中")
        self.status_label.setObjectName("statusOnline")
        for text in ["通知", "刷新", "最小化", "最大化", "关闭"]:
            label = QLabel(text)
            label.setObjectName("windowTool")
            title_layout.addWidget(label)
        title_layout.addWidget(self.user_label)
        title_layout.addWidget(self.status_label)
        root.addWidget(title_row)

        nav_row = QWidget()
        nav_row.setObjectName("navRow")
        nav_layout = QHBoxLayout(nav_row)
        nav_layout.setContentsMargins(10, 0, 10, 0)
        nav_layout.setSpacing(8)
        brand = QLabel("WELD-CELL")
        brand.setObjectName("brandLabel")
        nav_layout.addWidget(brand)
        nav_layout.addSpacing(18)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for key, text in self.PAGES:
            button = QPushButton(text)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, page=key: self.pageChanged.emit(page))
            self.group.addButton(button)
            self._buttons[key] = button
            nav_layout.addWidget(button)

        nav_layout.addStretch(1)
        self.time_label = QLabel()
        self.time_label.setObjectName("topMeta")
        self.version_label = QLabel(f"版本号：{self.version}")
        self.version_label.setObjectName("topMeta")
        nav_layout.addWidget(self.time_label)
        nav_layout.addWidget(self.version_label)
        root.addWidget(nav_row)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_time)
        self.timer.start(1000)
        self._update_time()
        self.set_active_page("execution")

    def set_active_page(self, page: str) -> None:
        button = self._buttons.get(page)
        if button is not None:
            button.setChecked(True)

    def _update_time(self) -> None:
        self.time_label.setText(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
