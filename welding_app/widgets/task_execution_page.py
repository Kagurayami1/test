from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from welding_app.widgets.bottom_monitor_panel import BottomMonitorPanel
from welding_app.widgets.execution_control_panel import ExecutionControlPanel
from welding_app.widgets.simulation_panel import SimulationPanel
from welding_app.widgets.weld_task_panel import WeldTaskPanel


class TaskExecutionPage(QWidget):
    def __init__(
        self,
        task_panel: WeldTaskPanel,
        simulation_panel: SimulationPanel,
        execution_panel: ExecutionControlPanel,
        bottom_monitor: BottomMonitorPanel,
    ) -> None:
        super().__init__()
        self.setObjectName("pageShell")

        root = QHBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        left_center_column = QVBoxLayout()
        left_center_column.setSpacing(6)

        upper_workspace = QHBoxLayout()
        upper_workspace.setSpacing(6)
        # 原 330px 下「焊缝编号」列（Stretch）被 0/2/3 列挤没；加宽并限制最大避免占满仿真区
        task_panel.setFixedWidth(440)
        upper_workspace.addWidget(task_panel)
        upper_workspace.addWidget(simulation_panel, stretch=1)
        left_center_column.addLayout(upper_workspace, stretch=1)

        bottom_monitor.setMinimumHeight(148)
        bottom_monitor.setMaximumHeight(165)
        left_center_column.addWidget(bottom_monitor)

        execution_panel.setFixedWidth(312)
        root.addLayout(left_center_column, stretch=1)
        root.addWidget(execution_panel)
