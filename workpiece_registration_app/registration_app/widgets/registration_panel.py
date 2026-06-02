from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class RegistrationPanel(QWidget):
    pointCloudSelected = Signal(str)
    stlSelected = Signal(str)
    manualChanged = Signal()
    coarseRequested = Signal()
    fineRequested = Signal()
    exportRequested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        input_group = QGroupBox("输入")
        input_layout = QFormLayout(input_group)
        self.point_cloud_path = QLineEdit()
        self.point_cloud_path.setReadOnly(True)
        self.stl_path = QLineEdit()
        self.stl_path.setReadOnly(True)
        self.btn_cloud = QPushButton("选择点云")
        self.btn_stl = QPushButton("选择 STL")
        input_layout.addRow(self.btn_cloud, self.point_cloud_path)
        input_layout.addRow(self.btn_stl, self.stl_path)
        layout.addWidget(input_group)

        tcp_group = QGroupBox("采集时刻 TCP（相机系点云→基座）")
        tcp_layout = QFormLayout(tcp_group)
        self.tcp_x = self._spin(-5000.0, 5000.0, " mm")
        self.tcp_y = self._spin(-5000.0, 5000.0, " mm")
        self.tcp_z = self._spin(-5000.0, 5000.0, " mm")
        self.tcp_rx = self._spin(-180.0, 180.0, " deg")
        self.tcp_ry = self._spin(-180.0, 180.0, " deg")
        self.tcp_rz = self._spin(-180.0, 180.0, " deg")
        tcp_layout.addRow("X", self.tcp_x)
        tcp_layout.addRow("Y", self.tcp_y)
        tcp_layout.addRow("Z", self.tcp_z)
        tcp_layout.addRow("Rx", self.tcp_rx)
        tcp_layout.addRow("Ry", self.tcp_ry)
        tcp_layout.addRow("Rz", self.tcp_rz)
        layout.addWidget(tcp_group)

        manual_group = QGroupBox("手动初值")
        manual_layout = QFormLayout(manual_group)
        self.tx = self._spin(-5000.0, 5000.0, " mm")
        self.ty = self._spin(-5000.0, 5000.0, " mm")
        self.tz = self._spin(-5000.0, 5000.0, " mm")
        self.rx = self._spin(-180.0, 180.0, " deg")
        self.ry = self._spin(-180.0, 180.0, " deg")
        self.rz = self._spin(-180.0, 180.0, " deg")
        manual_layout.addRow("Tx", self.tx)
        manual_layout.addRow("Ty", self.ty)
        manual_layout.addRow("Tz", self.tz)
        manual_layout.addRow("Rx", self.rx)
        manual_layout.addRow("Ry", self.ry)
        manual_layout.addRow("Rz", self.rz)
        layout.addWidget(manual_group)

        action_group = QGroupBox("配准")
        action_layout = QVBoxLayout(action_group)
        self.status = QLabel("请先选择点云和 STL；不会手动初值也可以直接点自动粗配准")
        self.btn_coarse = QPushButton("自动粗配准")
        self.btn_fine = QPushButton("精配准 ICP")
        self.btn_export = QPushButton("导出结果 JSON")
        row = QHBoxLayout()
        row.addWidget(self.btn_coarse)
        row.addWidget(self.btn_fine)
        action_layout.addLayout(row)
        action_layout.addWidget(self.btn_export)
        action_layout.addWidget(self.status)
        layout.addWidget(action_group)
        layout.addStretch(1)

        self.btn_cloud.clicked.connect(self._choose_cloud)
        self.btn_stl.clicked.connect(self._choose_stl)
        self.btn_coarse.clicked.connect(self.coarseRequested)
        self.btn_fine.clicked.connect(self.fineRequested)
        self.btn_export.clicked.connect(self.exportRequested)
        for spin in (self.tx, self.ty, self.tz, self.rx, self.ry, self.rz):
            spin.valueChanged.connect(lambda _value: self.manualChanged.emit())

    def manual_transform_values(self) -> tuple[float, float, float, float, float, float]:
        return (
            float(self.tx.value()),
            float(self.ty.value()),
            float(self.tz.value()),
            float(self.rx.value()),
            float(self.ry.value()),
            float(self.rz.value()),
        )

    def capture_tcp_values(self) -> tuple[float, float, float, float, float, float]:
        return (
            float(self.tcp_x.value()),
            float(self.tcp_y.value()),
            float(self.tcp_z.value()),
            float(self.tcp_rx.value()),
            float(self.tcp_ry.value()),
            float(self.tcp_rz.value()),
        )

    def set_status(self, message: str) -> None:
        self.status.setText(message)

    @staticmethod
    def _spin(minimum: float, maximum: float, suffix: str) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(4)
        spin.setSingleStep(0.1)
        spin.setSuffix(suffix)
        return spin

    def _choose_cloud(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择点云", "", "Point Cloud (*.pcd *.ply);;All Files (*)")
        if path:
            self.point_cloud_path.setText(path)
            self.pointCloudSelected.emit(path)

    def _choose_stl(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择 STL", "", "STL (*.stl);;All Files (*)")
        if path:
            self.stl_path.setText(path)
            self.stlSelected.emit(path)
