from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from welding_app.config import APP_NAME, APP_VERSION, DEFAULT_USER


class TopNavigationBar(QWidget):
    pageChanged = Signal(str)
    userInfoRequested = Signal()
    minimizeRequested = Signal()
    maximizeRequested = Signal()
    closeRequested = Signal()

    PAGES = [
        ("execution", "任务执行"),
        ("workpiece", "工件管理"),
        ("reports", "生产报表"),
        ("settings", "参数设置"),
    ]

    def __init__(
        self,
        *,
        app_name: str = APP_NAME,
        version: str = APP_VERSION,
        user: str = DEFAULT_USER,
    ) -> None:
        super().__init__()
        self.setObjectName("topNavigationBar")
        self.app_name = app_name
        self.version = version
        self.user = user
        self._buttons: dict[str, QPushButton] = {}
        self._drag_pos: QPoint | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        title_row = QWidget()
        title_row.setObjectName("titleRow")
        title_layout = QHBoxLayout(title_row)
        title_layout.setContentsMargins(10, 3, 10, 2)
        title_layout.setSpacing(10)
        title = QLabel(self.app_name)
        title.setObjectName("appTitle")
        title_layout.addWidget(title)
        title_layout.addStretch(1)
        self.user_button = QPushButton(f"当前用户：{self.user}")
        self.user_button.setObjectName("topUserButton")
        self.user_button.clicked.connect(self.userInfoRequested.emit)
        title_layout.addWidget(self.user_button)
        self.minimize_button = QPushButton("最小化")
        self.maximize_button = QPushButton("最大化")
        self.close_button = QPushButton("关闭")
        for button in [self.minimize_button, self.maximize_button]:
            button.setObjectName("windowToolButton")
            button.setFixedHeight(22)
            title_layout.addWidget(button)
        self.close_button.setObjectName("windowCloseButton")
        self.close_button.setFixedHeight(22)
        title_layout.addWidget(self.close_button)
        self.minimize_button.clicked.connect(self.minimizeRequested.emit)
        self.maximize_button.clicked.connect(self.maximizeRequested.emit)
        self.close_button.clicked.connect(self.closeRequested.emit)
        root.addWidget(title_row)

        nav_row = QWidget()
        nav_row.setObjectName("navRow")
        nav_layout = QHBoxLayout(nav_row)
        nav_layout.setContentsMargins(10, 0, 10, 0)
        nav_layout.setSpacing(8)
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
        self.time_label.setObjectName("timeLabel")
        nav_layout.addWidget(self.time_label)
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

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_pos is None:
            super().mouseMoveEvent(event)
            return
        window = self.window()
        delta = event.globalPosition().toPoint() - self._drag_pos
        window.move(window.pos() + delta)
        self._drag_pos = event.globalPosition().toPoint()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.maximizeRequested.emit()
        super().mouseDoubleClickEvent(event)
