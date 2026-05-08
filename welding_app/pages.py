from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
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
    QPushButton,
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


class ProductionReportPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageShell")
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        cards = QHBoxLayout()
        for title, value, accent in [
            ("焊接总数", "152 件", "#3bc7ff"),
            ("合格率", "98.5%", "#37d99e"),
            ("焊接时间", "16.3 h", "#3bc7ff"),
            ("在线时间", "21.5 h", "#3bc7ff"),
            ("报警次数", "3 次", "#ff6b78"),
        ]:
            card = QFrame()
            card.setObjectName("statCard")
            layout = QVBoxLayout(card)
            label = QLabel(title)
            label.setObjectName("statusCardTitle")
            value_label = QLabel(value)
            value_label.setObjectName("statusCardValue")
            value_label.setStyleSheet(f"color:{accent};")
            layout.addWidget(label)
            layout.addWidget(value_label)
            cards.addWidget(card)
        root.addLayout(cards)

        charts = QGridLayout()
        for idx, (title, chart_type) in enumerate([
            ("焊接数量统计", "bar"),
            ("报警分类统计", "donut"),
            ("焊接时间趋势", "line"),
        ]):
            panel = QFrame()
            panel.setObjectName("industrialPanel")
            layout = QVBoxLayout(panel)
            label = QLabel(title)
            label.setObjectName("sectionTitle")
            layout.addWidget(label)
            layout.addWidget(ChartCanvas(chart_type), stretch=1)
            charts.addWidget(panel, 0, idx)
        root.addLayout(charts, stretch=1)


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
        title = QLabel("工业机器人焊接执行控制系统")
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
