from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QWidget

from welding_app.domain.weld_task import WeldTask
from welding_app.widgets.bottom_monitor_panel import BottomMonitorPanel
from welding_app.widgets.execution_control_panel import ExecutionControlPanel
from welding_app.widgets.log_panel import LogPanel
from welding_app.widgets.task_execution_page import TaskExecutionPage
from welding_app.widgets.weld_task_panel import WeldTaskPanel


def test_weld_task_panel_starts_empty() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    panel = WeldTaskPanel()
    app.processEvents()

    assert panel.table.rowCount() == 0


def test_weld_task_panel_reports_checked_seam_ids() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    panel = WeldTaskPanel()
    panel.set_tasks(
        [
            WeldTask(
                seam_id="W0001",
                selected=True,
                status="待执行",
                process_no="WPS-001",
            ),
            WeldTask(
                seam_id="W0002",
                selected=False,
                status="待执行",
                process_no="WPS-001",
            ),
        ]
    )
    app.processEvents()

    assert panel.checked_seam_ids() == ["W0001"]


def test_task_execution_page_starts_with_task_panel_collapsed() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    task_panel = WeldTaskPanel()
    page = TaskExecutionPage(
        task_panel,
        QWidget(),
        ExecutionControlPanel(),
        BottomMonitorPanel(LogPanel()),
    )
    app.processEvents()

    assert task_panel.isHidden()
    assert not page._expand_slot.isHidden()
    assert not page._expand_btn.isHidden()
