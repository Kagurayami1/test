from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QMouseEvent
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from welding_app.config import APP_LOGO_PATH, APP_NAME, APP_VERSION, DEFAULT_USER, PROJECT_ROOT
from welding_app.widgets.icon_utils import app_logo_pixmap, themed_svg_icon


class TopNavigationBar(QWidget):
    CONTROL_BUTTON_SIZE = QSize(30, 22)
    CONTROL_ICON_SIZE = QSize(16, 16)
    NAV_ICON_SIZE = QSize(16, 16)
    USER_ICON_SIZE = QSize(14, 14)
    APP_LOGO_HEIGHT = 28

    pageChanged = Signal(str)
    userInfoRequested = Signal()
    minimizeRequested = Signal()
    maximizeRequested = Signal()
    closeRequested = Signal()

    PAGES = [
        ("execution", "任务执行"),
        ("workpiece", "工件管理"),
        ("devices", "设备管理"),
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
        self._is_maximized: bool | None = None
        self._icon_dir = PROJECT_ROOT / "resources" / "icons"
        self._window_icons = {
            "minimize": QIcon(str(self._icon_dir / "window_minimize.svg")),
            "maximize": QIcon(str(self._icon_dir / "window_maximize.svg")),
            "restore": QIcon(str(self._icon_dir / "window_restore.svg")),
            "close": QIcon(str(self._icon_dir / "window_close.svg")),
        }
        self._page_icons = {
            "execution": themed_svg_icon(self._icon_dir / "任务执行.svg", self.NAV_ICON_SIZE),
            "workpiece": themed_svg_icon(self._icon_dir / "工件管理.svg", self.NAV_ICON_SIZE),
            "devices": themed_svg_icon(self._icon_dir / "设备管理.svg", self.NAV_ICON_SIZE),
            "reports": themed_svg_icon(self._icon_dir / "生产报表.svg", self.NAV_ICON_SIZE),
            "settings": themed_svg_icon(self._icon_dir / "参数设置.svg", self.NAV_ICON_SIZE),
        }

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        title_row = QWidget()
        title_row.setObjectName("titleRow")
        title_layout = QHBoxLayout(title_row)
        title_layout.setContentsMargins(10, 2, 10, 2)
        title_layout.setSpacing(10)

        logo_pix = app_logo_pixmap(APP_LOGO_PATH, self.APP_LOGO_HEIGHT)
        if not logo_pix.isNull():
            self._logo_label = QLabel()
            self._logo_label.setObjectName("appLogo")
            self._logo_label.setPixmap(logo_pix)
            self._logo_label.setFixedSize(logo_pix.size())
            self._logo_label.setToolTip(self.app_name)
            title_layout.addWidget(
                self._logo_label,
                0,
                Qt.AlignmentFlag.AlignVCenter,
            )

        title = QLabel(self.app_name)
        title.setObjectName("appTitle")
        title_layout.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)
        title_layout.addStretch(1)
        self.user_button = QPushButton()
        self.user_button.setObjectName("topUserButton")
        self.user_button.setIcon(themed_svg_icon(self._icon_dir / "用户.svg", self.USER_ICON_SIZE, "#a9c0d3"))
        self.user_button.setIconSize(self.USER_ICON_SIZE)
        self.user_button.setFixedSize(self.CONTROL_BUTTON_SIZE)
        self.user_button.setToolTip(f"当前用户：{self.user}")
        self.user_button.clicked.connect(self.userInfoRequested.emit)
        title_layout.addWidget(self.user_button)

        self.minimize_button = self._create_window_button("minimize", "最小化")
        self.maximize_button = self._create_window_button("maximize", "最大化")
        self.close_button = self._create_window_button("close", "关闭", close=True)
        title_layout.addWidget(self.minimize_button)
        title_layout.addWidget(self.maximize_button)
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
            button.setIcon(self._page_icons[key])
            button.setIconSize(self.NAV_ICON_SIZE)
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
        self.set_maximized(False)

    def set_active_page(self, page: str) -> None:
        button = self._buttons.get(page)
        if button is not None:
            button.setChecked(True)

    def set_maximized(self, maximized: bool) -> None:
        if self._is_maximized == maximized:
            return
        self._is_maximized = maximized
        icon_key = "restore" if maximized else "maximize"
        tip = "窗口化" if maximized else "最大化"
        self.maximize_button.setIcon(self._window_icons[icon_key])
        self.maximize_button.setToolTip(tip)

    def _update_time(self) -> None:
        self.time_label.setText(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def _create_window_button(self, icon_key: str, tip: str, *, close: bool = False) -> QPushButton:
        button = QPushButton()
        button.setObjectName("windowCloseButton" if close else "windowToolButton")
        button.setIcon(self._window_icons[icon_key])
        button.setIconSize(self.CONTROL_ICON_SIZE)
        button.setFixedSize(self.CONTROL_BUTTON_SIZE)
        button.setToolTip(tip)
        return button

    def _window_is_maximized(self) -> bool:
        window = self.window()
        if hasattr(window, "is_app_maximized"):
            return bool(window.is_app_maximized())
        return window.isMaximized()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and not self._window_is_maximized():
            self._drag_pos = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_pos is None or self._window_is_maximized():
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
