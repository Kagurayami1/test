from __future__ import annotations

from datetime import datetime

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QButtonGroup,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from welding_app.views.geometry_view import GeometryView


class PreviewCanvas(QFrame):
    def __init__(self, mode: str = "workpiece") -> None:
        super().__init__()
        self.mode = mode
        self.setObjectName("previewCanvas")
        self.setMinimumHeight(220)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        h = self.height()
        painter.setPen(QPen(QColor("#294257"), 1))
        for x in range(24, w, 28):
            painter.drawLine(x, 0, x - 80, h)
        painter.setPen(QPen(QColor("#30495e"), 2))
        painter.setBrush(QColor("#1a2631"))
        painter.drawRoundedRect(int(w * 0.20), int(h * 0.35), int(w * 0.58), int(h * 0.28), 8, 8)
        painter.setPen(QPen(QColor("#ffb020"), 4))
        y = int(h * 0.49)
        painter.drawLine(int(w * 0.26), y, int(w * 0.72), y - 18)
        painter.drawLine(int(w * 0.34), y + 36, int(w * 0.67), y + 16)
        painter.setPen(QPen(QColor("#3bc7ff"), 2))
        painter.drawText(18, 28, "3D Workpiece Preview")


class ChartCanvas(QFrame):
    def __init__(self, chart_type: str) -> None:
        super().__init__()
        self.chart_type = chart_type
        self.setObjectName("chartCanvas")
        self.setMinimumHeight(190)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(18, 18, -18, -18)
        if self.chart_type == "bar":
            values = [38, 64, 92, 58, 73, 48, 69]
            bar_w = max(14, int(rect.width() / (len(values) * 2)))
            for i, value in enumerate(values):
                x = rect.left() + i * bar_w * 2 + 12
                height = int(rect.height() * value / 100)
                painter.setBrush(QColor("#188de0"))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(x, rect.bottom() - height, bar_w, height, 4, 4)
        elif self.chart_type == "donut":
            center_rect = rect.adjusted(42, 16, -42, -16)
            colors = ["#188de0", "#37d99e", "#ffbd4a", "#ff6b78"]
            start = 0
            for span, color in zip([125, 96, 70, 69], colors):
                painter.setPen(QPen(QColor(color), 16))
                painter.drawArc(center_rect, start * 16, span * 16)
                start += span
        else:
            points = [(0, 45), (1, 60), (2, 54), (3, 76), (4, 70), (5, 92), (6, 88)]
            painter.setPen(QPen(QColor("#3bc7ff"), 3))
            last = None
            for idx, value in points:
                x = rect.left() + int(rect.width() * idx / 6)
                y = rect.bottom() - int(rect.height() * value / 100)
                if last:
                    painter.drawLine(last[0], last[1], x, y)
                painter.setBrush(QColor("#3bc7ff"))
                painter.drawEllipse(x - 3, y - 3, 6, 6)
                last = (x, y)


class WorkpieceManagerPage(QWidget):
    def __init__(self, geometry_view: GeometryView | None = None) -> None:
        super().__init__()
        self.geometry_view = geometry_view or GeometryView()
        self.setObjectName("pageShell")

        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        left = QFrame()
        left.setObjectName("industrialPanel")
        left.setFixedWidth(310)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(10)
        title = QLabel("工件列表")
        title.setObjectName("sectionTitle")
        self.list_widget = QListWidget()
        for name in ["WELD-CELL-09", "WELD-CELL-08", "WELD-CELL-07"]:
            self.list_widget.addItem(QListWidgetItem(name))
        self.list_widget.setCurrentRow(0)
        left_layout.addWidget(title)
        left_layout.addWidget(self.list_widget, stretch=1)

        button_grid = QGridLayout()
        buttons = [
            ("导入点云", self._load_point_cloud, "ghostButton"),
            ("导入STL", self._load_stl, "ghostButton"),
            ("显示TCP轨迹", self._show_tcp_trajectory, "primaryButton"),
            ("清空视图", self.geometry_view.clear_scene, "ghostButton"),
            ("新增", None, "ghostButton"),
            ("查看详情", None, "ghostButton"),
        ]
        for index, (text, slot, obj_name) in enumerate(buttons):
            button = QPushButton(text)
            button.setObjectName(obj_name)
            if slot is not None:
                button.clicked.connect(slot)
            button_grid.addWidget(button, index // 2, index % 2)
        left_layout.addLayout(button_grid)

        right = QFrame()
        right.setObjectName("industrialPanel")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(12, 12, 12, 12)
        right_layout.setSpacing(10)
        preview_title = QLabel("工件3D预览 / 点云 / STL / TCP轨迹")
        preview_title.setObjectName("sectionTitle")
        right_layout.addWidget(preview_title)
        right_layout.addWidget(self.geometry_view, stretch=1)

        info = QFrame()
        info.setObjectName("subCard")
        form = QFormLayout(info)
        form.addRow("工件名称", QLabel("WELD-CELL-09"))
        form.addRow("工件编号", QLabel("WC09-2026"))
        form.addRow("创建时间", QLabel("2026-05-08 10:22"))
        form.addRow("文件路径", QLabel("D:/projects/WELD-CELL-09.stl"))
        form.addRow("焊缝数量", QLabel("8"))
        form.addRow("备注", QLabel("可导入 PCD 点云、STL 模型，并预览 TCP/焊缝轨迹"))
        right_layout.addWidget(info)

        root.addWidget(left)
        root.addWidget(right, stretch=1)

    def _load_point_cloud(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入点云",
            "",
            "Point Cloud (*.pcd);;All Files (*.*)",
        )
        if path:
            self.geometry_view.load_point_cloud(path)

    def _load_stl(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入 STL 模型",
            "",
            "STL Model (*.stl);;All Files (*.*)",
        )
        if path:
            self.geometry_view.load_stl(path)

    def _show_tcp_trajectory(self) -> None:
        t = np.linspace(0.0, 1.0, 80)
        points = np.column_stack([
            0.20 + 0.42 * t,
            0.10 * np.sin(t * np.pi * 2.0),
            0.28 + 0.05 * np.sin(t * np.pi),
        ])
        self.geometry_view.show_tcp_trajectory(points)


class ProductionReportBarChart(QFrame):
    """静态双柱图：平焊缝 / 立焊缝，Y 轴 0–100（与参考界面一致）。"""

    def __init__(
        self,
        *,
        title: str,
        legend: str,
        values: tuple[float, float],
        y_max: float = 100.0,
        decimals: int = 2,
    ) -> None:
        super().__init__()
        self.setObjectName("productionReportChart")
        self._title = title
        self._legend = legend
        self._values = values
        self._y_max = y_max
        self._decimals = decimals
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        bg = QColor("#0d141c")
        grid = QColor("#2a3f52")
        axis_text = QColor("#c5d5e0")
        title_color = QColor("#e8f4fc")
        bar_color = QColor("#2dd4bf")

        painter.fillRect(self.rect(), bg)

        margin_l, margin_r, margin_t, margin_b = 50, 14, 52, 32
        chart = QRectF(
            float(margin_l),
            float(margin_t),
            float(self.width() - margin_l - margin_r),
            float(self.height() - margin_t - margin_b),
        )

        font_title = QFont(self.font())
        font_title.setPointSize(max(10, self.font().pointSize()))
        font_title.setBold(True)
        painter.setFont(font_title)
        painter.setPen(title_color)
        painter.drawText(
            QRectF(8, 4, float(self.width() - 16), 22),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
            self._title,
        )

        painter.setFont(self.font())
        legend_x = 12.0
        legend_y = 28.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bar_color)
        painter.drawRoundedRect(QRectF(legend_x, legend_y, 10, 10), 2, 2)
        painter.setPen(axis_text)
        painter.drawText(
            QRectF(legend_x + 16, legend_y - 2, float(self.width() - margin_l - 24), 16),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self._legend,
        )

        y0 = chart.bottom()
        painter.setPen(QPen(grid, 1))
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = chart.top() + chart.height() * frac
            painter.drawLine(QPointF(chart.left(), y), QPointF(chart.right(), y))
        painter.drawLine(QPointF(chart.left(), y0), QPointF(chart.right(), y0))

        painter.setPen(axis_text)
        for i, frac in enumerate((1.0, 0.75, 0.5, 0.25, 0.0)):
            y = chart.top() + chart.height() * (i * 0.25)
            val = self._y_max * (1.0 - i * 0.25)
            label = f"{val:.1f}" if self._y_max >= 10 else f"{val:g}"
            painter.drawText(
                QRectF(2, y - 8, float(margin_l - 10), 16),
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                label,
            )

        cats = ("平焊缝", "立焊缝")
        slot_w = chart.width() / len(cats)
        bar_w = min(56.0, slot_w * 0.45)
        fmt = f"{{:.{self._decimals}f}}"

        for i, (cat, v) in enumerate(zip(cats, self._values, strict=True)):
            cx = chart.left() + slot_w * (i + 0.5)
            x = cx - bar_w / 2
            h = max(0.0, min(1.0, v / self._y_max)) * chart.height()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bar_color)
            painter.drawRoundedRect(QRectF(x, y0 - h, bar_w, h), 3, 3)

            painter.setPen(axis_text)
            painter.drawText(
                QRectF(chart.left() + slot_w * i, y0 + 4, slot_w, 20),
                int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop),
                cat,
            )
            painter.setPen(QColor("#e8f4fc"))
            painter.drawText(
                QRectF(x - 10, y0 - h - 18, bar_w + 20, 16),
                int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom),
                fmt.format(v),
            )


class ProductionReportDonutChart(QFrame):
    """静态双段环形图（平焊缝 / 立焊缝）。"""

    def __init__(
        self,
        *,
        title: str,
        segments: tuple[tuple[float, str, QColor], tuple[float, str, QColor]],
    ) -> None:
        super().__init__()
        self.setObjectName("productionReportChart")
        self._title = title
        self._segments = segments
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        bg = QColor("#0d141c")
        title_color = QColor("#e8f4fc")
        legend_text = QColor("#c5d5e0")

        painter.fillRect(self.rect(), bg)

        font_title = QFont(self.font())
        font_title.setPointSize(max(10, self.font().pointSize()))
        font_title.setBold(True)
        painter.setFont(font_title)
        painter.setPen(title_color)
        painter.drawText(
            QRectF(8, 4, float(self.width() - 16), 22),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter),
            self._title,
        )

        total = sum(s[0] for s in self._segments)
        if total <= 0:
            total = 1.0

        side = min(self.width() - 24, self.height() - 72)
        cx = self.width() / 2
        cy = (self.height() + 28) / 2 - 6
        outer = side * 0.42
        inner = outer * 0.58

        outer_rect = QRectF(cx - outer, cy - outer, 2 * outer, 2 * outer)
        start = 90.0 * 16
        for value, _name, color in self._segments:
            span = (value / total) * 360.0 * 16
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawPie(outer_rect, int(start), int(span))
            start += span

        painter.setBrush(bg)
        painter.drawEllipse(QRectF(cx - inner, cy - inner, 2 * inner, 2 * inner))

        legend_y = float(self.height() - 22)
        x = 14.0
        for value, name, color in self._segments:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(x, legend_y, 10, 10), 2, 2)
            painter.setPen(legend_text)
            pct = 100.0 * value / total
            painter.drawText(
                QRectF(x + 16, legend_y - 2, 160, 16),
                f"{name}  {pct:.1f}%",
            )
            x += min(200.0, self.width() / 2 - 20)


class ProductionReportPage(QWidget):
    """生产日报 / 月报静态界面（数据写死，与参考图一致）。"""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageShell")

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(0)

        header = QFrame()
        header.setObjectName("productionReportHeader")
        header.setStyleSheet(
            "#productionReportHeader { background: #0a1018; border: 1px solid #2a3f52; border-radius: 0; }"
        )
        header_root = QVBoxLayout(header)
        header_root.setContentsMargins(10, 8, 10, 8)
        header_root.setSpacing(6)

        row1 = QHBoxLayout()
        self._tab_daily = QPushButton("生产日报")
        self._tab_daily.setCheckable(True)
        self._tab_daily.setObjectName("reportTabButton")
        self._tab_monthly = QPushButton("生产月报")
        self._tab_monthly.setCheckable(True)
        self._tab_monthly.setObjectName("reportTabButton")
        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)
        self._tab_group.addButton(self._tab_daily)
        self._tab_group.addButton(self._tab_monthly)
        self._tab_daily.setChecked(True)

        self._title_label = QLabel("生产日报报表")
        self._title_label.setObjectName("productionReportMainTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._btn_clear = QPushButton("清空")
        self._btn_print = QPushButton("打印")
        for b in (self._btn_clear, self._btn_print):
            b.setObjectName("reportOutlineButton")

        row1.addWidget(self._tab_daily)
        row1.addWidget(self._tab_monthly)
        row1.addStretch(1)
        row1.addWidget(self._title_label, stretch=2)
        row1.addStretch(1)
        row1.addWidget(self._btn_clear)
        row1.addWidget(self._btn_print)

        row2 = QHBoxLayout()
        self._time_label = QLabel()
        self._time_label.setObjectName("productionReportSubLabel")
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row2.addStretch(1)
        row2.addWidget(self._time_label)
        row2.addStretch(1)

        header_root.addLayout(row1)
        header_root.addLayout(row2)
        root.addWidget(header)

        body = QHBoxLayout()
        body.setSpacing(10)
        body.setContentsMargins(0, 10, 0, 0)

        left_col = QVBoxLayout()
        left_col.setSpacing(10)
        panel_bar1 = QFrame()
        panel_bar1.setObjectName("industrialPanel")
        lay_b1 = QVBoxLayout(panel_bar1)
        lay_b1.setContentsMargins(8, 6, 8, 8)
        lay_b1.addWidget(
            ProductionReportBarChart(
                title="焊接长度统计表",
                legend="累计焊接长度/m",
                values=(14.16, 3.23),
                decimals=2,
            ),
            stretch=1,
        )
        panel_bar2 = QFrame()
        panel_bar2.setObjectName("industrialPanel")
        lay_b2 = QVBoxLayout(panel_bar2)
        lay_b2.setContentsMargins(8, 6, 8, 8)
        lay_b2.addWidget(
            ProductionReportBarChart(
                title="焊接数量统计表",
                legend="累计焊缝数量/条",
                values=(21.0, 9.0),
                y_max=100.0,
                decimals=0,
            ),
            stretch=1,
        )
        left_col.addWidget(panel_bar1, stretch=1)
        left_col.addWidget(panel_bar2, stretch=1)

        mid = QFrame()
        mid.setObjectName("industrialPanel")
        mid.setMinimumWidth(280)
        mid_layout = QVBoxLayout(mid)
        mid_layout.setContentsMargins(0, 8, 0, 8)
        mid_layout.setSpacing(0)

        rows = [
            ("开机时长 (min)", "108.1"),
            ("工作时长 (min)", "78.3"),
            ("总工件数 (个)", "102"),
            ("总焊缝数 (个)", "30"),
            ("平焊缝个数 (个)", "21"),
            ("立焊缝个数 (个)", "9"),
            ("单层单道焊缝 (个)", "30"),
            ("多层多道焊缝 (个)", "0"),
            ("累计焊接长度 (米)", "17.4"),
            ("起弧焊接时长 (min)", "53.9"),
            ("燃弧率 (%)", "68.8"),
        ]
        for name, val in rows:
            row = QFrame()
            row.setObjectName("productionReportKpiRow")
            hl = QHBoxLayout(row)
            hl.setContentsMargins(14, 8, 14, 8)
            ln = QLabel(name)
            ln.setObjectName("productionReportKpiName")
            lv = QLabel(val)
            lv.setObjectName("productionReportKpiValue")
            hl.addWidget(ln, stretch=1)
            hl.addWidget(lv)
            mid_layout.addWidget(row)

        mid_layout.addStretch(1)

        flat_color = QColor("#6ec8f0")
        vert_color = QColor("#1e5a8c")

        right_col = QVBoxLayout()
        right_col.setSpacing(10)
        panel_d1 = QFrame()
        panel_d1.setObjectName("industrialPanel")
        ld1 = QVBoxLayout(panel_d1)
        ld1.setContentsMargins(8, 6, 8, 8)
        ld1.addWidget(
            ProductionReportDonutChart(
                title="焊接长度统计图",
                segments=(
                    (14.16, "平焊缝", flat_color),
                    (3.23, "立焊缝", vert_color),
                ),
            ),
            stretch=1,
        )
        panel_d2 = QFrame()
        panel_d2.setObjectName("industrialPanel")
        ld2 = QVBoxLayout(panel_d2)
        ld2.setContentsMargins(8, 6, 8, 8)
        ld2.addWidget(
            ProductionReportDonutChart(
                title="焊接数量统计图",
                segments=(
                    (21.0, "平焊缝", flat_color),
                    (9.0, "立焊缝", vert_color),
                ),
            ),
            stretch=1,
        )
        right_col.addWidget(panel_d1, stretch=1)
        right_col.addWidget(panel_d2, stretch=1)

        body.addLayout(left_col, stretch=38)
        body.addWidget(mid, stretch=28)
        body.addLayout(right_col, stretch=34)
        root.addLayout(body, stretch=1)

        self._apply_report_styles()
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._tick_clock)
        self._clock_timer.start(1000)
        self._tick_clock()

        self._tab_daily.clicked.connect(self._sync_report_header)
        self._tab_monthly.clicked.connect(self._sync_report_header)
        self._btn_clear.clicked.connect(self._on_clear)
        self._btn_print.clicked.connect(self._on_print)

    def _tick_clock(self) -> None:
        self._time_label.setText(f"当前时间: {datetime.now().strftime('%H:%M:%S')}")

    def _sync_report_header(self) -> None:
        if self._tab_monthly.isChecked():
            self._title_label.setText("生产月报报表")
        else:
            self._title_label.setText("生产日报报表")

    def _on_clear(self) -> None:
        QMessageBox.information(
            self,
            "清空",
            "当前为静态演示界面，报表数据未接入业务；清空功能将在对接数据源后启用。",
        )

    def _on_print(self) -> None:
        QMessageBox.information(
            self,
            "打印",
            "当前为静态演示界面；打印功能将在对接报表服务后启用。",
        )

    def _apply_report_styles(self) -> None:
        self.setStyleSheet(
            """
            QLabel#productionReportMainTitle {
                color: #f0f8ff;
                font-size: 18px;
                font-weight: 700;
            }
            QLabel#productionReportSubLabel {
                color: #b8ccdd;
                font-size: 12px;
            }
            QPushButton#reportTabButton {
                background: #132433;
                color: #9db4c8;
                border: 1px solid #2a4a62;
                border-radius: 2px;
                padding: 6px 18px;
                font-weight: 600;
            }
            QPushButton#reportTabButton:checked {
                background: #1a3c52;
                color: #e8f4fc;
                border-color: #3bc7ff;
            }
            QPushButton#reportTabButton:hover:!checked {
                background: #1a3042;
                color: #d7e8f4;
            }
            QPushButton#reportOutlineButton {
                background: transparent;
                color: #d7e8f4;
                border: 1px solid #4a6d88;
                border-radius: 2px;
                padding: 5px 16px;
                min-width: 52px;
            }
            QPushButton#reportOutlineButton:hover {
                background: #152a3d;
                border-color: #5eb8e8;
            }
            QFrame#productionReportKpiRow {
                background: transparent;
                border-bottom: 1px solid #1e3245;
            }
            QLabel#productionReportKpiName {
                color: #c5d5e0;
                font-size: 12px;
            }
            QLabel#productionReportKpiValue {
                color: #f0f8ff;
                font-size: 13px;
                font-weight: 600;
            }
            """
        )

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._tick_clock()


class ParameterSettingsPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageShell")
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        categories = QListWidget()
        categories.setObjectName("industrialPanel")
        for item in ["系统参数", "标定参数", "工件参数", "焊接参数", "安全参数", "其他设置"]:
            categories.addItem(item)
        categories.setCurrentRow(3)
        categories.setFixedWidth(220)
        root.addWidget(categories)

        panel = QFrame()
        panel.setObjectName("industrialPanel")
        layout = QVBoxLayout(panel)
        title = QLabel("焊接参数")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        form_box = QFrame()
        form_box.setObjectName("subCard")
        form = QFormLayout(form_box)
        for name, value, suffix in [
            ("起弧电流", 220, "A"),
            ("起弧电压", 24.0, "V"),
            ("焊接电流", 220, "A"),
            ("焊接电压", 23.5, "V"),
            ("焊接速度", 8.0, "mm/s"),
            ("摆焊频率", 2.0, "Hz"),
            ("摆幅", 2.0, "mm"),
            ("层间停留", 0.5, "s"),
        ]:
            spin = QDoubleSpinBox()
            spin.setRange(0, 500)
            spin.setDecimals(1)
            spin.setValue(float(value))
            spin.setSuffix(f" {suffix}")
            form.addRow(name, spin)
        layout.addWidget(form_box)
        btns = QHBoxLayout()
        btns.addStretch(1)
        save = QPushButton("保存")
        save.setObjectName("primaryButton")
        restore = QPushButton("恢复默认")
        restore.setObjectName("ghostButton")
        btns.addWidget(save)
        btns.addWidget(restore)
        layout.addLayout(btns)
        layout.addStretch(1)
        root.addWidget(panel, stretch=1)


class UserManagerPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageShell")
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        users = QListWidget()
        users.setObjectName("industrialPanel")
        for item in ["admin    管理员", "operator 操作员", "technician 技术员"]:
            users.addItem(item)
        users.setCurrentRow(0)
        users.setFixedWidth(300)
        root.addWidget(users)

        panel = QFrame()
        panel.setObjectName("industrialPanel")
        layout = QVBoxLayout(panel)
        title = QLabel("用户信息")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        form_box = QFrame()
        form_box.setObjectName("subCard")
        form = QFormLayout(form_box)
        username = QLineEdit("admin")
        role = QComboBox()
        role.addItems(["管理员", "操作员", "技术员"])
        password = QLineEdit("******")
        password.setEchoMode(QLineEdit.EchoMode.Password)
        confirm = QLineEdit("******")
        confirm.setEchoMode(QLineEdit.EchoMode.Password)
        remark = QTextEdit("系统管理员账户")
        remark.setMaximumHeight(90)
        form.addRow("用户名", username)
        form.addRow("角色", role)
        form.addRow("密码", password)
        form.addRow("确认密码", confirm)
        form.addRow("备注", remark)
        layout.addWidget(form_box)
        btns = QHBoxLayout()
        for text, obj in [("添加", "ghostButton"), ("修改", "ghostButton"), ("删除", "dangerButton"), ("保存", "primaryButton")]:
            btn = QPushButton(text)
            btn.setObjectName(obj)
            btns.addWidget(btn)
        btns.addStretch(1)
        layout.addLayout(btns)
        layout.addStretch(1)
        root.addWidget(panel, stretch=1)


class LoginPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("loginPage")
        root = QHBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 28)
        root.setSpacing(24)

        art = PreviewCanvas("login")
        art.setMinimumWidth(560)
        root.addWidget(art, stretch=1)

        card = QFrame()
        card.setObjectName("loginCard")
        card.setFixedWidth(420)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(14)
        title = QLabel("邦普工业自动化焊接执行软件")
        title.setObjectName("sectionTitle")
        user = QLineEdit("admin")
        user.setPlaceholderText("用户名")
        password = QLineEdit("******")
        password.setPlaceholderText("密码")
        password.setEchoMode(QLineEdit.EchoMode.Password)
        remember = QLabel("记住密码                         忘记密码?")
        remember.setObjectName("sectionSubTitle")
        login = QPushButton("登录")
        login.setObjectName("primaryButton")
        version = QLabel("版本号 V1.0.0")
        version.setObjectName("sectionSubTitle")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addSpacing(10)
        layout.addWidget(user)
        layout.addWidget(password)
        layout.addWidget(remember)
        layout.addWidget(login)
        layout.addStretch(1)
        layout.addWidget(version)
        root.addWidget(card)
