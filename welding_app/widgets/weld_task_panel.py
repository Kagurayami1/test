from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class WeldTask:
    seam_id: str
    selected: bool
    status: str
    process_no: str


class WeldTaskTableHorizontalHeader(QHeaderView):
    """「选中」列表头：左侧全选复选框 + 「选中」标签。"""

    selectAllToggled = Signal(bool)

    def __init__(self, table: QTableWidget) -> None:
        super().__init__(Qt.Orientation.Horizontal, table)
        self._select_all = QCheckBox(self)
        self._select_all.setObjectName("taskSelectAllCheck")
        self._select_all.setToolTip("全选 / 全不选")
        self._select_all.toggled.connect(lambda checked: self.selectAllToggled.emit(checked))

        self._label = QLabel("选中", self)
        self._label.setObjectName("taskHeaderSelectLabel")

        self.geometriesChanged.connect(self._layout_select_all)

    def _section_rect(self, logical: int) -> QRect:
        pos = self.sectionPosition(logical)
        w = self.sectionSize(logical)
        return QRect(pos, 0, w, self.height())

    def _layout_select_all(self) -> None:
        r = self._section_rect(0)
        if r.width() <= 0 or r.height() <= 0:
            return
        ch = self._select_all.sizeHint()
        lh = self._label.sizeHint()
        y_cb = r.top() + max(0, (r.height() - ch.height()) // 2)
        y_lb = r.top() + max(0, (r.height() - lh.height()) // 2)
        x0 = r.left() + 4
        self._select_all.setGeometry(x0, y_cb, ch.width(), ch.height())
        text_x = x0 + ch.width() + 4
        text_w = max(1, r.right() - text_x - 4)
        self._label.setGeometry(text_x, y_lb, text_w, lh.height())
        self._label.raise_()
        self._select_all.raise_()

    def set_master_checked(self, checked: bool) -> None:
        self._select_all.blockSignals(True)
        self._select_all.setChecked(checked)
        self._select_all.blockSignals(False)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._layout_select_all()


class WeldTaskPanel(QWidget):
    taskSelected = Signal(str)
    checkedWeldsChanged = Signal(object)
    collapseRequested = Signal()
    PROCESS_OPTIONS = ["WPS-001", "WPS-002", "WPS-003", "WPS-004", "WPS-005"]

    STATUS_COLORS = {
        "待执行": QColor("#9aa9b8"),
        "执行中": QColor("#35b7ff"),
        "已完成": QColor("#37d99e"),
        "异常": QColor("#ff6b78"),
    }

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("industrialPanel")
        self._row_checks: list[QCheckBox] = []
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel("焊缝任务列表")
        title.setObjectName("sectionTitle")
        workpiece = QLabel("当前工件：WELD-CELL-09")
        workpiece.setObjectName("sectionSubTitle")
        title_col.addWidget(title)
        title_col.addWidget(workpiece)
        header_row.addLayout(title_col, 1)

        self._collapse_btn = QToolButton()
        self._collapse_btn.setObjectName("taskListToggleBtn")
        self._collapse_btn.setText("◀")
        self._collapse_btn.setToolTip("收起任务列表")
        self._collapse_btn.setFixedSize(22, 22)
        self._collapse_btn.setAutoRaise(True)
        self._collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._collapse_btn.clicked.connect(self.collapseRequested.emit)
        header_row.addWidget(self._collapse_btn, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(header_row)

        self.table = QTableWidget(0, 4)
        self.table.setObjectName("weldTaskTable")
        self._table_header = WeldTaskTableHorizontalHeader(self.table)
        self.table.setHorizontalHeader(self._table_header)
        self._table_header.selectAllToggled.connect(self._apply_select_all)
        self.table.setHorizontalHeaderLabels(["", "焊缝编号", "工艺号", "执行状态"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        hdr = self.table.horizontalHeader()
        hdr.setMinimumSectionSize(40)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setColumnWidth(0, 80)
        self.table.cellClicked.connect(self._on_cell_clicked)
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
        root.addWidget(summary)

        self.set_tasks([])

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._table_header._layout_select_all()

    def set_tasks(self, tasks: list[WeldTask]) -> None:
        self._row_checks.clear()
        self.table.setRowCount(len(tasks))
        combo_min_w = 96
        for row, task in enumerate(tasks):
            self.table.setRowHeight(row, 34)
            values = ["", task.seam_id, "", task.status]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 3:
                    color = self.STATUS_COLORS.get(task.status, QColor("#9aa9b8"))
                    item.setForeground(color)
                    item.setData(Qt.ItemDataRole.UserRole, task.status)
                self.table.setItem(row, col, item)

            checkbox = QCheckBox()
            checkbox.setObjectName("taskSelectCheck")
            checkbox.setTristate(False)
            checkbox.setChecked(task.selected)
            checkbox.toggled.connect(lambda _checked, r=row: self._on_row_checkbox_toggled(r))
            self.table.setCellWidget(row, 0, self._checkbox_cell(checkbox))
            self._row_checks.append(checkbox)

            process_combo = QComboBox()
            process_combo.setObjectName("taskProcessCombo")
            process_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
            process_combo.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )
            process_combo.addItems(self.PROCESS_OPTIONS)
            process_combo.setCurrentText(task.process_no)
            process_combo.setMinimumWidth(
                max(combo_min_w, process_combo.sizeHint().width() + 4)
            )
            self.table.setCellWidget(row, 2, process_combo)
        completed = sum(1 for task in tasks if task.status == "已完成")
        percent = int(completed / max(1, len(tasks)) * 100)
        self._sync_select_all_checkbox()
        self._update_selected_count()
        self.progress_label.setText(f"任务进度：{percent}%")
        self.progress.setValue(percent)
        self._table_header._layout_select_all()
        self.table.resizeColumnToContents(1)
        self.table.resizeColumnToContents(3)
        if self.table.columnWidth(1) < 56:
            self.table.setColumnWidth(1, 56)
        if tasks:
            self._emit_task_for_row(0)
        self.checkedWeldsChanged.emit(self.checked_seam_ids())

    def checked_seam_ids(self) -> list[str]:
        result: list[str] = []
        for row in range(self.table.rowCount()):
            checkbox = self._checkbox_at(row)
            item = self.table.item(row, 1)
            if checkbox is not None and checkbox.isChecked() and item is not None:
                result.append(item.text())
        return result

    @staticmethod
    def _checkbox_cell(checkbox: QCheckBox) -> QWidget:
        cell = QWidget()
        layout = QHBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch(1)
        layout.addWidget(checkbox)
        layout.addStretch(1)
        return cell

    def _checkbox_at(self, row: int) -> QCheckBox | None:
        if 0 <= row < len(self._row_checks):
            return self._row_checks[row]
        return None

    def _on_row_checkbox_toggled(self, row: int) -> None:
        self._sync_select_all_checkbox()
        self._update_selected_count()
        self._emit_task_for_row(row)
        self.checkedWeldsChanged.emit(self.checked_seam_ids())

    def _on_cell_clicked(self, row: int, column: int) -> None:
        if row < 0:
            return
        if column == 0:
            return
        self._emit_task_for_row(row)

    def _apply_select_all(self, checked: bool) -> None:
        for row in range(self.table.rowCount()):
            checkbox = self._checkbox_at(row)
            if checkbox is not None:
                checkbox.blockSignals(True)
                checkbox.setChecked(checked)
                checkbox.blockSignals(False)
        self._sync_select_all_checkbox()
        self._update_selected_count()
        self.checkedWeldsChanged.emit(self.checked_seam_ids())

    def _sync_select_all_checkbox(self) -> None:
        total = self.table.rowCount()
        if total == 0:
            self._table_header.set_master_checked(False)
            return
        n = sum(
            1
            for row in range(total)
            if (cb := self._checkbox_at(row)) is not None and cb.isChecked()
        )
        self._table_header.set_master_checked(n == total)

    def _update_selected_count(self) -> None:
        selected = 0
        total = self.table.rowCount()
        for row in range(total):
            checkbox = self._checkbox_at(row)
            if checkbox is not None and checkbox.isChecked():
                selected += 1
        self.selected_label.setText(f"已选择：{selected} / {total}")

    def _emit_task_for_row(self, row: int) -> None:
        if row < 0 or row >= self.table.rowCount():
            return
        item = self.table.item(row, 1)
        if item is not None:
            self.taskSelected.emit(item.text())
