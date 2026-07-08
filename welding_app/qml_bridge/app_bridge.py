from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from welding_app.config import APP_NAME, APP_VERSION, DEFAULT_USER
from welding_app.qml_bridge._list_model import DictListModel


_PAGE_TITLES = {
    "task-exec": "任务执行",
    "workpiece-mgr": "工件管理",
    "device-mgr": "设备管理",
    "global-params-calibration": "标定参数",
    "global-params-welding": "焊接参数",
    "global-params-system": "系统参数",
    "global-params-workpiece": "工件参数",
    "global-params-security": "安全参数",
    "report": "生产报表",
}


class AppBridge(QObject):
    """Application-level state and actions exposed to QML."""

    currentPageChanged = Signal()
    currentTimeChanged = Signal()
    windowActionRequested = Signal(str)
    overlayGeometryChanged = Signal()

    def __init__(self, *, user: str = DEFAULT_USER) -> None:
        super().__init__()
        self._current_page = "task-exec"
        self._current_time = ""
        self._user = user
        self.pages = DictListModel(
            ("key", "title"),
            [{"key": key, "title": title} for key, title in _PAGE_TITLES.items()],
        )
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._update_time)
        self._timer.start()
        self._update_time()

    @Property(str, constant=True)
    def appName(self) -> str:
        return APP_NAME

    @Property(str, constant=True)
    def version(self) -> str:
        return APP_VERSION

    @Property(str, constant=True)
    def currentUser(self) -> str:
        return self._user

    @Property(str, constant=True)
    def userLabel(self) -> str:
        return f"当前用户: {self._user}"

    @Property(str, notify=currentTimeChanged)
    def currentTime(self) -> str:
        return self._current_time

    @Property(str, notify=currentPageChanged)
    def currentPage(self) -> str:
        return self._current_page

    @Property(str, notify=currentPageChanged)
    def currentPageTitle(self) -> str:
        return _PAGE_TITLES.get(self._current_page, self._current_page)

    @Slot(str)
    def switchPage(self, page_key: str) -> None:
        if page_key not in _PAGE_TITLES or page_key == self._current_page:
            return
        self._current_page = page_key
        self.currentPageChanged.emit()

    @Slot(str, result=bool)
    def isCurrentPage(self, page_key: str) -> bool:
        return page_key == self._current_page

    @Slot(str)
    def requestWindowAction(self, action: str) -> None:
        if action in {"minimize", "maximize", "close"}:
            self.windowActionRequested.emit(action)

    @Slot()
    def notifyOverlayGeometryChanged(self) -> None:
        self.overlayGeometryChanged.emit()

    def _update_time(self) -> None:
        value = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if value == self._current_time:
            return
        self._current_time = value
        self.currentTimeChanged.emit()
