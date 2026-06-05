from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QMouseEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from welding_app.config import APP_LOGO_PATH, PROJECT_ROOT
from welding_app.widgets.icon_utils import app_logo_pixmap


class RegistrationTitleBar(QWidget):
    """与焊接仿真软件同款的无边框自定义标题栏（logo + 标题 + 窗口控制按钮）。"""

    CONTROL_BUTTON_SIZE = QSize(30, 22)
    CONTROL_ICON_SIZE = QSize(16, 16)
    APP_LOGO_HEIGHT = 28

    minimizeRequested = Signal()
    maximizeRequested = Signal()
    closeRequested = Signal()

    def __init__(self, app_name: str = "邦普自动化规划软件") -> None:
        super().__init__()
        self.setObjectName("topNavigationBar")
        self.app_name = app_name
        self._drag_pos: QPoint | None = None
        self._is_maximized: bool | None = None
        self._icon_dir = PROJECT_ROOT / "resources" / "icons"
        self._window_icons = {
            "minimize": QIcon(str(self._icon_dir / "window_minimize.svg")),
            "maximize": QIcon(str(self._icon_dir / "window_maximize.svg")),
            "restore": QIcon(str(self._icon_dir / "window_restore.svg")),
            "close": QIcon(str(self._icon_dir / "window_close.svg")),
        }

        title_row = QWidget(self)
        title_row.setObjectName("titleRow")
        title_layout = QHBoxLayout(self)
        title_layout.setContentsMargins(10, 2, 10, 2)
        title_layout.setSpacing(10)

        logo_pix = app_logo_pixmap(APP_LOGO_PATH, self.APP_LOGO_HEIGHT)
        if not logo_pix.isNull():
            logo_label = QLabel()
            logo_label.setObjectName("appLogo")
            logo_label.setPixmap(logo_pix)
            logo_label.setFixedSize(logo_pix.size())
            logo_label.setToolTip(self.app_name)
            title_layout.addWidget(logo_label, 0, Qt.AlignmentFlag.AlignVCenter)

        title = QLabel(self.app_name)
        title.setObjectName("appTitle")
        title_layout.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)
        title_layout.addStretch(1)

        self.minimize_button = self._create_window_button("minimize", "最小化")
        self.maximize_button = self._create_window_button("maximize", "最大化")
        self.close_button = self._create_window_button("close", "关闭", close=True)
        title_layout.addWidget(self.minimize_button)
        title_layout.addWidget(self.maximize_button)
        title_layout.addWidget(self.close_button)

        self.minimize_button.clicked.connect(self.minimizeRequested.emit)
        self.maximize_button.clicked.connect(self.maximizeRequested.emit)
        self.close_button.clicked.connect(self.closeRequested.emit)

        self.set_maximized(False)

    def _create_window_button(self, icon_key: str, tip: str, *, close: bool = False) -> QPushButton:
        button = QPushButton()
        button.setObjectName("windowCloseButton" if close else "windowToolButton")
        button.setIcon(self._window_icons[icon_key])
        button.setIconSize(self.CONTROL_ICON_SIZE)
        button.setFixedSize(self.CONTROL_BUTTON_SIZE)
        button.setToolTip(tip)
        return button

    def set_maximized(self, maximized: bool) -> None:
        if self._is_maximized == maximized:
            return
        self._is_maximized = maximized
        icon_key = "restore" if maximized else "maximize"
        self.maximize_button.setIcon(self._window_icons[icon_key])
        self.maximize_button.setToolTip("窗口化" if maximized else "最大化")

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
