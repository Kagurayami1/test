from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Property, Signal, Slot

from welding_app.qml_bridge._list_model import DictListModel


class LogModel(DictListModel):
    """Runtime log model consumed by the QML bottom monitor and status bar."""

    latestStatusTextChanged = Signal()

    def __init__(self) -> None:
        super().__init__(
            ("timestamp", "level", "message", "line", "color"),
            [
                self._make_row("WARN", "焊机未接入，状态栏显示为未接入"),
                self._make_row("INFO", "邦普工业自动化焊接执行软件启动完成"),
                self._make_row("INFO", "QML Bridge 已就绪"),
            ],
        )

    @staticmethod
    def _color_for_level(level: str) -> str:
        normalized = level.upper()
        if normalized == "ERROR":
            return "#ff6b78"
        if normalized == "WARN":
            return "#ffc857"
        return "#9aa9b8"

    def _make_row(self, level: str, message: str) -> dict[str, str]:
        normalized = level.upper()
        timestamp = datetime.now().strftime("%H:%M:%S")
        return {
            "timestamp": timestamp,
            "level": normalized,
            "message": message,
            "line": f"[{timestamp}] [{normalized}] {message}",
            "color": self._color_for_level(normalized),
        }

    @Property(str, notify=latestStatusTextChanged)
    def latestStatusText(self) -> str:
        latest = self.row_at(self.rowCount() - 1)
        if latest is None:
            return "日志就绪"
        return "日志就绪" if latest["level"] == "INFO" else f"{latest['level']}: {latest['message']}"

    @Slot(str, str)
    def appendLog(self, level: str, message: str) -> None:
        self.append(level, message)

    def append(self, level: str, message: str) -> None:
        self.append_row(self._make_row(level, message))
        self.latestStatusTextChanged.emit()
