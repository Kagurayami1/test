from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class WeldTask:
    seam_id: str
    selected: bool
    status: str
    process_no: str


class WeldTaskPanel(QWidget):
    taskSelected = Signal(str)

    STATUS_COLORS = {
        "待执行": QColor("#9aa9b8"),
        "执行中": QColor("#35b7ff"),
        "已完成": QColor("#37d99e"),
        "异常": QColor("#ff6b78"),
    }

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("industrialPanel")
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        header = QVBoxLayout()
        header.setSpacing(3)
        title = QLabel("焊缝任务列表")
        title.setObjectName("sectionTitle")
        workpiece = QLabel("当前工件：WELD-CELL-09")
        workpiece.setObjectName("sectionSubTitle")
        header.addWidget(title)
        header.addWidget(workpiece)
        root.addLayout(header)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["焊缝编号", "选中", "执行状态", "工艺号"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._emit_current_task)
        root.addWidget(self.table, stretch=1)

        summary = QWidget()
        summary.setObjectName("taskSummary")
        summary_layout = QVBoxLayout(summary)
        summary_layout.setContentsMargins(8, 8, 8, 8)
        summary_layout.setSpacing(8)
        row = QHBoxLayout()
        self.selected_label = QLabel("已选择：1 / 8")
        self.selected_label.setObjectName("sectionSubTitle")
        self.progress_label = QLabel("任务进度：25%")
        self.progress_label.setObjectName("sectionSubTitle")
        row.addWidget(self.selected_label)
        row.addStretch(1)
        row.addWidget(self.progress_label)
        summary_layout.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(25)
        summary_layout.addWidget(self.progress)
        select_all = QPushButton("全选")
        select_all.setObjectName("ghostButton")
        select_all.clicked.connect(self._select_all)
        summary_layout.addWidget(select_all)
        root.addWidget(summary)

        self.set_tasks([
            WeldTask("001", True, "执行中", "WPS-001"),
            WeldTask("002", False, "待执行", "WPS-001"),
            WeldTask("003", False, "待执行", "WPS-002"),
            WeldTask("004", False, "已完成", "WPS-002"),
            WeldTask("005", False, "已完成", "WPS-003"),
            WeldTask("006", False, "异常", "WPS-003"),
            WeldTask("007", False, "待执行", "WPS-004"),
            WeldTask("008", False, "待执行", "WPS-004"),
        ])

    def set_tasks(self, tasks: list[WeldTask]) -> None:
        self.table.setRowCount(len(tasks))
        for row, task in enumerate(tasks):
            values = [task.seam_id, "是" if task.selected else "否", task.status, task.process_no]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 2:
                    color = self.STATUS_COLORS.get(task.status, QColor("#9aa9b8"))
                    item.setForeground(color)
                    item.setData(Qt.ItemDataRole.UserRole, task.status)
                if task.selected:
                    item.setBackground(QColor("#132a3a"))
                self.table.setItem(row, col, item)
        if tasks:
            self.table.selectRow(0)
        completed = sum(1 for task in tasks if task.status == "已完成")
        selected = sum(1 for task in tasks if task.selected)
        percent = int(completed / max(1, len(tasks)) * 100)
        self.selected_label.setText(f"已选择：{selected} / {len(tasks)}")
        self.progress_label.setText(f"任务进度：{percent}%")
        self.progress.setValue(percent)

    def _emit_current_task(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        item = self.table.item(row, 0)
        if item is not None:
            self.taskSelected.emit(item.text())

    def _select_all(self) -> None:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 1)
            if item is not None:
                item.setText("是")
        self.selected_label.setText(f"已选择：{self.table.rowCount()} / {self.table.rowCount()}")
