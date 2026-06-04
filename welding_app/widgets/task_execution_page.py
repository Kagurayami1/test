from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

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

        self._task_panel = task_panel
        self._task_panel.setFixedWidth(440)

        root = QHBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        left_center_column = QVBoxLayout()
        left_center_column.setSpacing(6)

        upper_workspace = QHBoxLayout()
        upper_workspace.setContentsMargins(0, 0, 0, 0)
        upper_workspace.setSpacing(6)

        upper_workspace.addWidget(self._task_panel)

        # 收起时占位在仿真区左侧，与「仿真/点云」切换条错开，不悬浮遮挡
        self._expand_btn = QToolButton()
        self._expand_btn.setObjectName("taskListToggleBtn")
        self._expand_btn.setText("▶")
        self._expand_btn.setToolTip("展开焊缝任务列表")
        self._expand_btn.setFixedSize(22, 22)
        self._expand_btn.setAutoRaise(True)
        self._expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._expand_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._expand_btn.clicked.connect(self._expand_task_panel)
        self._expand_btn.hide()

        expand_slot = QWidget()
        expand_slot.setObjectName("taskExpandSlot")
        expand_slot.setFixedWidth(28)
        expand_slot_layout = QVBoxLayout(expand_slot)
        expand_slot_layout.setContentsMargins(0, 6, 0, 0)
        expand_slot_layout.setSpacing(0)
        expand_slot_layout.addWidget(
            self._expand_btn,
            0,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
        )
        expand_slot_layout.addStretch(1)
        self._expand_slot = expand_slot
        self._expand_slot.hide()

        upper_workspace.addWidget(self._expand_slot)
        upper_workspace.addWidget(simulation_panel, stretch=1)

        self._task_panel.collapseRequested.connect(self._collapse_task_panel)

        left_center_column.addLayout(upper_workspace, stretch=1)

        bottom_monitor.setMinimumHeight(148)
        bottom_monitor.setMaximumHeight(165)
        left_center_column.addWidget(bottom_monitor)

        execution_panel.setFixedWidth(312)
        root.addLayout(left_center_column, stretch=1)
        root.addWidget(execution_panel)
        self._collapse_task_panel()

    def _collapse_task_panel(self) -> None:
        self._task_panel.hide()
        self._expand_slot.show()
        self._expand_btn.show()

    def expand_task_panel(self) -> None:
        self._expand_task_panel()

    def _expand_task_panel(self) -> None:
        self._expand_slot.hide()
        self._expand_btn.hide()
        self._task_panel.show()
