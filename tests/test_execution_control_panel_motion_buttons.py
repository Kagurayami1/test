from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QPushButton

from welding_app.widgets.execution_control_panel import ExecutionControlPanel


def _ensure_app() -> QApplication:
    return QApplication.instance() or QApplication(sys.argv)


def _button(panel: ExecutionControlPanel, label: str) -> QPushButton:
    for button in panel.findChildren(QPushButton):
        if label in button.text():
            return button
    raise AssertionError(f"button not found: {label}")


def test_start_button_emits_real_task_request() -> None:
    _ensure_app()
    panel = ExecutionControlPanel()
    hits: list[str] = []
    panel.startTaskRequested.connect(lambda: hits.append("start"))

    _button(panel, "开始").click()

    assert hits == ["start"]


def test_stop_button_emits_emergency_stop_before_pause() -> None:
    _ensure_app()
    panel = ExecutionControlPanel()
    events: list[str] = []
    panel.emergencyStopRequested.connect(lambda: events.append("stop"))
    panel.pauseRequested.connect(lambda paused: events.append(f"pause:{paused}"))

    _button(panel, "停止").click()

    assert events == ["stop", "pause:True"]
