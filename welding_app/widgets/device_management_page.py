from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from welding_app.backend.hardware.types import DeviceParameterSpec
from welding_app.config import (
    DEFAULT_HARDWARE_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
    DEFAULT_HARDWARE_ROBOT_BACKEND,
    DEFAULT_HARDWARE_ROBOT_IP,
)


class DeviceManagementPage(QWidget):
    """Device management UI driven by generic robot/camera backend interfaces."""

    robotConnectRequested = Signal(str)
    robotDisconnectRequested = Signal()
    cameraConnectRequested = Signal(int)
    cameraDisconnectRequested = Signal()
    robotPowerOnRequested = Signal()
    robotPowerOffRequested = Signal()
    robotEnableRequested = Signal()
    robotDisableRequested = Signal()
    cameraParametersApplyRequested = Signal(object)
    refreshRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageShell")
        self._parameter_widgets: dict[str, QWidget] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        header = QFrame()
        header.setObjectName("industrialPanel")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 8, 12, 8)
        title = QLabel("设备管理")
        title.setObjectName("sectionTitle")
        refresh_btn = QPushButton("刷新状态")
        refresh_btn.setObjectName("deviceActionButton")
        refresh_btn.clicked.connect(self.refreshRequested.emit)
        header_layout.addWidget(title)
        header_layout.addStretch(1)
        header_layout.addWidget(refresh_btn)
        root.addWidget(header)

        grid = QGridLayout()
        grid.setSpacing(12)
        grid.addWidget(self._build_robot_card(), 0, 0)
        grid.addWidget(self._build_camera_card(), 0, 1)
        grid.addWidget(self._build_camera_parameter_card(), 1, 0, 1, 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(1, 1)
        root.addLayout(grid, stretch=1)

    def _build_robot_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("industrialPanel")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        title = QLabel("机器人")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(8)
        self.robot_backend_label = QLabel(DEFAULT_HARDWARE_ROBOT_BACKEND)
        self.robot_backend_label.setObjectName("sectionSubTitle")
        self.robot_ip_edit = QLineEdit(DEFAULT_HARDWARE_ROBOT_IP)
        self.robot_state_label = QLabel("未连接")
        self.robot_state_label.setObjectName("stateValueWarn")
        self.robot_power_label = QLabel("—")
        self.robot_enable_label = QLabel("—")
        form.addRow("后端", self.robot_backend_label)
        form.addRow("机器人 IP", self.robot_ip_edit)
        form.addRow("连接状态", self.robot_state_label)
        form.addRow("上电状态", self.robot_power_label)
        form.addRow("使能状态", self.robot_enable_label)
        layout.addLayout(form)

        connect_row = QHBoxLayout()
        connect_btn = QPushButton("连接")
        connect_btn.setObjectName("devicePrimaryButton")
        disconnect_btn = QPushButton("断开")
        disconnect_btn.setObjectName("deviceActionButton")
        connect_btn.clicked.connect(lambda: self.robotConnectRequested.emit(self.robot_ip_edit.text()))
        disconnect_btn.clicked.connect(self.robotDisconnectRequested.emit)
        connect_row.addWidget(connect_btn)
        connect_row.addWidget(disconnect_btn)
        layout.addLayout(connect_row)

        action_row = QHBoxLayout()
        for text, signal in [
            ("上电", self.robotPowerOnRequested),
            ("下电", self.robotPowerOffRequested),
            ("使能", self.robotEnableRequested),
            ("下使能", self.robotDisableRequested),
        ]:
            btn = QPushButton(text)
            btn.setObjectName("deviceActionButton")
            btn.clicked.connect(signal.emit)
            action_row.addWidget(btn)
        layout.addLayout(action_row)
        layout.addStretch(1)
        return card

    def _build_camera_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("industrialPanel")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        title = QLabel("相机")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(8)
        self.camera_backend_label = QLabel(DEFAULT_HARDWARE_CAMERA_BACKEND)
        self.camera_backend_label.setObjectName("sectionSubTitle")
        self.camera_index_spin = QSpinBox()
        self.camera_index_spin.setRange(0, 32)
        self.camera_index_spin.setValue(DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX)
        self.camera_endpoint_label = QLabel("—")
        self.camera_state_label = QLabel("未连接")
        self.camera_state_label.setObjectName("stateValueWarn")
        form.addRow("后端", self.camera_backend_label)
        form.addRow("设备索引", self.camera_index_spin)
        form.addRow("设备地址/IP", self.camera_endpoint_label)
        form.addRow("连接状态", self.camera_state_label)
        layout.addLayout(form)

        row = QHBoxLayout()
        connect_btn = QPushButton("连接")
        connect_btn.setObjectName("devicePrimaryButton")
        disconnect_btn = QPushButton("断开")
        disconnect_btn.setObjectName("deviceActionButton")
        connect_btn.clicked.connect(lambda: self.cameraConnectRequested.emit(self.camera_index_spin.value()))
        disconnect_btn.clicked.connect(self.cameraDisconnectRequested.emit)
        row.addWidget(connect_btn)
        row.addWidget(disconnect_btn)
        layout.addLayout(row)
        layout.addStretch(1)
        return card

    def _build_camera_parameter_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("industrialPanel")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title = QLabel("相机 SDK 参数")
        title.setObjectName("sectionTitle")
        apply_btn = QPushButton("下发参数")
        apply_btn.setObjectName("devicePrimaryButton")
        apply_btn.clicked.connect(self._emit_camera_parameter_values)
        title_row.addWidget(title)
        title_row.addStretch(1)
        title_row.addWidget(apply_btn)
        layout.addLayout(title_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        self.camera_parameter_grid = QGridLayout(inner)
        self.camera_parameter_grid.setContentsMargins(0, 0, 0, 0)
        self.camera_parameter_grid.setHorizontalSpacing(12)
        self.camera_parameter_grid.setVerticalSpacing(8)
        self.camera_parameter_grid.setColumnStretch(0, 0)
        self.camera_parameter_grid.setColumnStretch(1, 1)
        self.camera_parameter_grid.setColumnStretch(2, 0)
        self.camera_parameter_grid.setColumnStretch(3, 1)
        scroll.setWidget(inner)
        layout.addWidget(scroll, stretch=1)
        return card

    def apply_device_status(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        robot = payload.get("robot")
        camera = payload.get("camera")
        self.robot_backend_label.setText(str(payload.get("robot_backend", DEFAULT_HARDWARE_ROBOT_BACKEND)))
        self.camera_backend_label.setText(str(payload.get("camera_backend", DEFAULT_HARDWARE_CAMERA_BACKEND)))
        self.robot_ip_edit.setText(str(payload.get("robot_ip", self.robot_ip_edit.text())))
        self.camera_index_spin.setValue(int(payload.get("camera_device_index", self.camera_index_spin.value()) or 0))

        self._set_state_label(self.robot_state_label, bool(getattr(robot, "ok", False)))
        self._set_state_label(self.camera_state_label, bool(getattr(camera, "ok", False)))
        endpoint = str(getattr(camera, "endpoint", "") or "").strip()
        self.camera_endpoint_label.setText(endpoint or "—")

        robot_fields = payload.get("robot_fields") if isinstance(payload.get("robot_fields"), dict) else {}
        self.robot_power_label.setText(self._bool_text(robot_fields.get("powered")))
        self.robot_enable_label.setText(self._bool_text(robot_fields.get("enabled")))

        specs = payload.get("camera_parameter_specs") or ()
        values = payload.get("camera_parameter_values") or {}
        self._rebuild_camera_parameters(tuple(specs), values if isinstance(values, dict) else {})

    @staticmethod
    def _set_state_label(label: QLabel, ok: bool) -> None:
        label.setText("已连接" if ok else "未连接")
        label.setObjectName("stateValueOk" if ok else "stateValueWarn")
        label.style().unpolish(label)
        label.style().polish(label)

    @staticmethod
    def _bool_text(value: object) -> str:
        if value is True:
            return "已开启"
        if value is False:
            return "关闭"
        return "—"

    def _rebuild_camera_parameters(
        self,
        specs: tuple[DeviceParameterSpec, ...],
        values: dict[str, Any],
    ) -> None:
        existing_keys = set(self._parameter_widgets)
        incoming_keys = {spec.key for spec in specs}
        if existing_keys == incoming_keys:
            self._apply_parameter_values(values)
            return
        while self.camera_parameter_grid.count():
            item = self.camera_parameter_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._parameter_widgets.clear()
        if not specs:
            return
        for index, spec in enumerate(specs):
            editor = self._create_parameter_editor(spec, values.get(spec.key, spec.default))
            self._parameter_widgets[spec.key] = editor
            label = QLabel(f"{spec.label}" + (f" ({spec.unit})" if spec.unit else ""))
            label.setObjectName("sectionSubTitle")
            row = index // 2
            col = (index % 2) * 2
            self.camera_parameter_grid.addWidget(label, row, col)
            self.camera_parameter_grid.addWidget(editor, row, col + 1)

    def _create_parameter_editor(self, spec: DeviceParameterSpec, value: Any) -> QWidget:
        if spec.value_type == "bool":
            box = QCheckBox()
            box.setChecked(bool(value))
            return box
        if spec.value_type == "choice":
            combo = QComboBox()
            for raw, label in spec.choices:
                combo.addItem(str(label), raw)
            idx = combo.findData(value)
            if idx >= 0:
                combo.setCurrentIndex(idx)
            return combo
        if spec.value_type == "int":
            spin = QSpinBox()
            spin.setRange(int(spec.minimum if spec.minimum is not None else -999999), int(spec.maximum if spec.maximum is not None else 999999))
            spin.setSingleStep(max(1, int(spec.step)))
            spin.setValue(int(value))
            return spin
        if spec.value_type == "float":
            spin = QDoubleSpinBox()
            spin.setRange(float(spec.minimum if spec.minimum is not None else -999999.0), float(spec.maximum if spec.maximum is not None else 999999.0))
            spin.setSingleStep(float(spec.step))
            spin.setDecimals(3)
            spin.setValue(float(value))
            return spin
        edit = QLineEdit(str(value))
        return edit

    def _apply_parameter_values(self, values: dict[str, Any]) -> None:
        for key, value in values.items():
            widget = self._parameter_widgets.get(key)
            if isinstance(widget, QCheckBox):
                widget.setChecked(bool(value))
            elif isinstance(widget, QComboBox):
                idx = widget.findData(value)
                if idx >= 0:
                    widget.setCurrentIndex(idx)
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(value))
            elif isinstance(widget, QDoubleSpinBox):
                widget.setValue(float(value))
            elif isinstance(widget, QLineEdit):
                widget.setText(str(value))

    def _emit_camera_parameter_values(self) -> None:
        values: dict[str, Any] = {}
        for key, widget in self._parameter_widgets.items():
            if isinstance(widget, QCheckBox):
                values[key] = widget.isChecked()
            elif isinstance(widget, QComboBox):
                values[key] = widget.currentData()
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                values[key] = widget.value()
            elif isinstance(widget, QLineEdit):
                values[key] = widget.text()
        self.cameraParametersApplyRequested.emit(values)
