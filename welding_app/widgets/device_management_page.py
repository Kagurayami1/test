from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from welding_app.backend.hardware.types import DeviceActionSpec, DeviceParameterSpec
from welding_app.backend.hardware.factories import list_camera_backends
from welding_app.config import (
    DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
    DEFAULT_HARDWARE_ROBOT_BACKEND,
    DEFAULT_HARDWARE_ROBOT_IP,
    PROJECT_ROOT,
)
from welding_app.widgets.icon_utils import themed_svg_icon


def _hero_banner(title: str, subtitle: str) -> QFrame:
    frame = QFrame()
    frame.setObjectName("deviceHeroBanner")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(6)
    t = QLabel(title)
    t.setObjectName("deviceHeroTitle")
    s = QLabel(subtitle)
    s.setObjectName("deviceHeroSubtitle")
    s.setWordWrap(True)
    layout.addWidget(t)
    layout.addWidget(s)
    return frame


def _icon_status_card(title: str, icon: str, *, accent: str) -> tuple[QFrame, QLabel]:
    card = QFrame()
    card.setObjectName("deviceStatusCard")
    card.setProperty("accent", accent)
    row = QHBoxLayout(card)
    row.setContentsMargins(14, 14, 14, 14)
    row.setSpacing(12)
    icon_label = QLabel(icon)
    icon_label.setObjectName("deviceStatusIcon")
    icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    text_col = QVBoxLayout()
    text_col.setSpacing(4)
    name_label = QLabel(title)
    name_label.setObjectName("deviceStatusCardName")
    value_label = QLabel("—")
    value_label.setObjectName("deviceStatusPillWarn")
    text_col.addWidget(name_label)
    text_col.addWidget(value_label)
    row.addWidget(icon_label)
    row.addLayout(text_col, stretch=1)
    return card, value_label


def _section_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("deviceSectionTitle")
    return label


def _field_row(label_text: str, widget: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(12)
    label = QLabel(label_text)
    label.setObjectName("deviceFieldLabel")
    label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    label.setFixedWidth(88)
    row.addWidget(label)
    row.addWidget(widget, stretch=1)
    return row


def _action_tile(title: str, subtitle: str, object_name: str) -> QPushButton:
    btn = QPushButton(f"{title}\n{subtitle}")
    btn.setObjectName(object_name)
    return btn


class DeviceManagementPage(QWidget):
    """设备管理：仪表盘式布局，机器人 / 相机二级分栏。"""

    robotConnectRequested = Signal(str)
    robotDisconnectRequested = Signal()
    cameraConnectRequested = Signal(str, int)
    cameraDisconnectRequested = Signal()
    robotPowerOnRequested = Signal()
    robotPowerOffRequested = Signal()
    robotEnableRequested = Signal()
    robotDisableRequested = Signal()
    cameraParametersApplyRequested = Signal(object)
    cameraActionRequested = Signal(str)
    refreshRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageShell")
        self._parameter_widgets: dict[str, QWidget] = {}
        self._icon_dir = PROJECT_ROOT / "resources" / "icons"

        shell = QFrame()
        shell.setObjectName("deviceMgmtShell")
        root = QVBoxLayout(shell)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        root.addWidget(self._build_top_bar())

        body = QHBoxLayout()
        body.setSpacing(10)
        self._sidebar = self._build_sidebar()
        self._stack = QStackedWidget()
        self._stack.setObjectName("deviceContentPanel")
        self._stack.addWidget(self._build_robot_page())
        self._stack.addWidget(self._build_camera_page())
        body.addWidget(self._sidebar)
        body.addWidget(self._stack, stretch=1)
        root.addLayout(body, stretch=1)

        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.addWidget(shell)

        self._nav_group.button(0).setChecked(True)
        self._on_nav_changed(0)

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("deviceMgmtTopBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)

        icon_path = self._icon_dir / "设备管理.svg"
        if icon_path.exists():
            page_icon = QLabel()
            page_icon.setPixmap(themed_svg_icon(icon_path, QSize(22, 22), "#7ec8ff").pixmap(22, 22))
            layout.addWidget(page_icon)

        title = QLabel("设备管理")
        title.setObjectName("deviceMgmtTopTitle")
        layout.addWidget(title)
        layout.addStretch(1)

        refresh_btn = QPushButton("↻  刷新状态")
        refresh_btn.setObjectName("deviceRefreshButton")
        refresh_btn.clicked.connect(self.refreshRequested.emit)
        layout.addWidget(refresh_btn)
        return bar

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("deviceSidebar")
        sidebar.setFixedWidth(176)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(8, 10, 8, 10)
        layout.setSpacing(8)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        for index, (text, icon) in enumerate((("机器人", "🤖"), ("相机", "📷"))):
            btn = QPushButton(f"  {icon}  {text}")
            btn.setObjectName("deviceNavButton")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked=False, i=index: self._on_nav_clicked(i))
            self._nav_group.addButton(btn, index)
            layout.addWidget(btn)

        layout.addStretch(1)
        return sidebar

    def _on_nav_clicked(self, index: int) -> None:
        self._nav_group.button(index).setChecked(True)
        self._on_nav_changed(index)

    def _on_nav_changed(self, index: int) -> None:
        if 0 <= index < self._stack.count():
            self._stack.setCurrentIndex(index)

    def _scroll_content(self, *widgets: QWidget) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)
        for widget in widgets:
            layout.addWidget(widget)
        layout.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _build_robot_page(self) -> QWidget:
        connect_row = QHBoxLayout()
        connect_row.setSpacing(12)
        connect_btn = QPushButton("连接")
        connect_btn.setObjectName("deviceConnectButton")
        disconnect_btn = QPushButton("断开")
        disconnect_btn.setObjectName("deviceDisconnectButton")
        connect_btn.clicked.connect(lambda: self.robotConnectRequested.emit(self.robot_ip_edit.text()))
        disconnect_btn.clicked.connect(self.robotDisconnectRequested.emit)
        connect_row.addWidget(connect_btn, stretch=1)
        connect_row.addWidget(disconnect_btn, stretch=1)

        tile_grid = QGridLayout()
        tile_grid.setSpacing(10)
        tiles = (
            _action_tile("上电", "给机器人上电", "deviceTileGreen"),
            _action_tile("下电", "关闭机器人电源", "deviceTileRed"),
            _action_tile("使能", "使机器人进入使能状态", "deviceTileBlue"),
            _action_tile("下使能", "退出使能状态", "deviceTileOrange"),
        )
        signals = (
            self.robotPowerOnRequested,
            self.robotPowerOffRequested,
            self.robotEnableRequested,
            self.robotDisableRequested,
        )
        for idx, (tile, signal) in enumerate(zip(tiles, signals)):
            tile.clicked.connect(signal.emit)
            tile_grid.addWidget(tile, idx // 2, idx % 2)

        ops_host = QWidget()
        ops_layout = QVBoxLayout(ops_host)
        ops_layout.setContentsMargins(0, 0, 0, 0)
        ops_layout.setSpacing(10)
        ops_layout.addWidget(_section_title("操作"))
        ops_layout.addLayout(connect_row)
        ops_layout.addLayout(tile_grid)

        return self._scroll_content(
            _hero_banner("机器人连接与控制", "管理机器人连接、上电与使能"),
            self._build_robot_status_row(),
            self._build_robot_connection_section(),
            ops_host,
        )

    def _build_camera_page(self) -> QWidget:
        connect_row = QHBoxLayout()
        connect_row.setSpacing(12)
        connect_btn = QPushButton("连接")
        connect_btn.setObjectName("deviceConnectButton")
        disconnect_btn = QPushButton("断开")
        disconnect_btn.setObjectName("deviceDisconnectButton")
        connect_btn.clicked.connect(
            lambda: self.cameraConnectRequested.emit(
                str(self.camera_backend_combo.currentData() or self.camera_backend_combo.currentText()),
                self.camera_index_spin.value(),
            )
        )
        disconnect_btn.clicked.connect(self.cameraDisconnectRequested.emit)
        connect_row.addWidget(connect_btn, stretch=1)
        connect_row.addWidget(disconnect_btn, stretch=1)

        tile_grid = QGridLayout()
        tile_grid.setSpacing(10)
        apply_tile = _action_tile("应用参数", "将当前参数写入相机", "deviceTileGreen")
        apply_tile.clicked.connect(self._emit_camera_parameter_values)
        refresh_tile = _action_tile("刷新状态", "重新读取连接与设备信息", "deviceTileBlue")
        refresh_tile.clicked.connect(self.refreshRequested.emit)
        tile_grid.addWidget(apply_tile, 0, 0)
        tile_grid.addWidget(refresh_tile, 0, 1)

        self.camera_action_grid = QGridLayout()
        self.camera_action_grid.setSpacing(10)

        ops_host = QWidget()
        ops_layout = QVBoxLayout(ops_host)
        ops_layout.setContentsMargins(0, 0, 0, 0)
        ops_layout.setSpacing(10)
        ops_layout.addWidget(_section_title("操作"))
        ops_layout.addLayout(connect_row)
        ops_layout.addLayout(tile_grid)
        ops_layout.addLayout(self.camera_action_grid)

        return self._scroll_content(
            _hero_banner("相机连接与控制", "管理相机连接、拍照参数与保护盖"),
            self._build_camera_status_row(),
            self._build_camera_connection_section(),
            ops_host,
            self._build_camera_parameter_section(),
        )

    def _build_robot_status_row(self) -> QWidget:
        host = QWidget()
        grid = QHBoxLayout(host)
        grid.setSpacing(10)
        c1, self.robot_state_label = _icon_status_card("连接状态", "🔗", accent="connect")
        c2, self.robot_power_label = _icon_status_card("上电状态", "⚡", accent="power")
        c3, self.robot_enable_label = _icon_status_card("使能状态", "🛡", accent="enable")
        grid.addWidget(c1, stretch=1)
        grid.addWidget(c2, stretch=1)
        grid.addWidget(c3, stretch=1)
        return host

    def _build_camera_status_row(self) -> QWidget:
        host = QWidget()
        grid = QHBoxLayout(host)
        grid.setSpacing(10)
        c1, self.camera_state_label = _icon_status_card("连接状态", "🔗", accent="connect")
        c2, self.camera_endpoint_card_label = _icon_status_card("设备地址", "📡", accent="info")
        c3, self.camera_index_card_label = _icon_status_card("设备序号", "#", accent="info")
        grid.addWidget(c1, stretch=1)
        grid.addWidget(c2, stretch=2)
        grid.addWidget(c3, stretch=1)
        return host

    def _build_robot_connection_section(self) -> QWidget:
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(_section_title("连接配置"))

        sub = QFrame()
        sub.setObjectName("deviceSubCard")
        sub_layout = QVBoxLayout(sub)
        sub_layout.setContentsMargins(16, 14, 16, 14)
        sub_layout.setSpacing(12)

        self.robot_backend_combo = QComboBox()
        self.robot_backend_combo.setObjectName("deviceBackendCombo")
        self.robot_backend_combo.addItem(DEFAULT_HARDWARE_ROBOT_BACKEND)
        self.robot_backend_combo.setEnabled(False)

        ip_host = QWidget()
        ip_row = QHBoxLayout(ip_host)
        ip_row.setContentsMargins(0, 0, 0, 0)
        ip_row.setSpacing(8)
        self.robot_ip_edit = QLineEdit(DEFAULT_HARDWARE_ROBOT_IP)
        save_btn = QPushButton("💾")
        save_btn.setFixedSize(36, 34)
        save_btn.setToolTip("保存当前 IP")
        save_btn.setObjectName("deviceActionButton")
        ip_row.addWidget(self.robot_ip_edit, stretch=1)
        ip_row.addWidget(save_btn)

        sub_layout.addLayout(_field_row("设备类型", self.robot_backend_combo))
        sub_layout.addLayout(_field_row("机器人 IP", ip_host))
        layout.addWidget(sub)
        return host

    def _build_camera_connection_section(self) -> QWidget:
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(_section_title("连接配置"))

        sub = QFrame()
        sub.setObjectName("deviceSubCard")
        sub_layout = QVBoxLayout(sub)
        sub_layout.setContentsMargins(16, 14, 16, 14)
        sub_layout.setSpacing(12)

        self.camera_backend_combo = QComboBox()
        self.camera_backend_combo.setObjectName("deviceBackendCombo")
        backends = list_camera_backends()
        for key, label in backends:
            self.camera_backend_combo.addItem(label, key)
        if not backends:
            self.camera_backend_combo.addItem(DEFAULT_HARDWARE_CAMERA_BACKEND, DEFAULT_HARDWARE_CAMERA_BACKEND)
        self._set_combo_text(self.camera_backend_combo, DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND)

        self.camera_index_spin = QSpinBox()
        self.camera_index_spin.setRange(0, 32)
        self.camera_index_spin.setValue(DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX)
        self.camera_index_spin.setMaximumWidth(160)

        sub_layout.addLayout(_field_row("设备类型", self.camera_backend_combo))
        sub_layout.addLayout(_field_row("设备序号", self.camera_index_spin))
        layout.addWidget(sub)
        return host

    def _build_camera_parameter_section(self) -> QWidget:
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(_section_title("相机参数"))

        sub = QFrame()
        sub.setObjectName("deviceSubCard")
        sub_inner = QVBoxLayout(sub)
        sub_inner.setContentsMargins(12, 12, 12, 12)
        sub_inner.setSpacing(8)

        hint = QLabel("曝光、范围、滤波等 · 连接相机后可应用")
        hint.setObjectName("deviceHeroSubtitle")
        sub_inner.addWidget(hint)

        param_host = QWidget()
        self.camera_parameter_grid = QGridLayout(param_host)
        self.camera_parameter_grid.setContentsMargins(4, 4, 4, 4)
        self.camera_parameter_grid.setHorizontalSpacing(16)
        self.camera_parameter_grid.setVerticalSpacing(10)
        self.camera_parameter_grid.setColumnStretch(0, 0)
        self.camera_parameter_grid.setColumnStretch(1, 1)
        self.camera_parameter_grid.setColumnStretch(2, 0)
        self.camera_parameter_grid.setColumnStretch(3, 1)
        sub_inner.addWidget(param_host)
        layout.addWidget(sub)
        return host

    def apply_device_status(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        robot = payload.get("robot")
        camera = payload.get("camera")

        robot_backend = str(payload.get("robot_backend", DEFAULT_HARDWARE_ROBOT_BACKEND))
        camera_backend = str(payload.get("camera_backend", DEFAULT_HARDWARE_CAMERA_BACKEND))
        self._set_combo_text(self.robot_backend_combo, robot_backend)
        if bool(getattr(camera, "ok", False)):
            self._set_combo_text(self.camera_backend_combo, camera_backend)

        self.robot_ip_edit.setText(str(payload.get("robot_ip", self.robot_ip_edit.text())))
        device_index = int(payload.get("camera_device_index", self.camera_index_spin.value()) or 0)
        self.camera_index_spin.setValue(device_index)
        self.camera_index_card_label.setText(str(device_index))

        self._set_connection_pill(self.robot_state_label, bool(getattr(robot, "ok", False)))
        self._set_connection_pill(self.camera_state_label, bool(getattr(camera, "ok", False)))

        endpoint = str(getattr(camera, "endpoint", "") or "").strip()
        self._set_text_pill(
            self.camera_endpoint_card_label,
            endpoint or "未获取",
            active=bool(endpoint),
            info=True,
        )
        self._set_text_pill(
            self.camera_index_card_label,
            str(device_index),
            active=True,
            info=True,
        )

        robot_fields = payload.get("robot_fields") if isinstance(payload.get("robot_fields"), dict) else {}
        self._set_text_pill(
            self.robot_power_label,
            self._bool_text(robot_fields.get("powered")),
            active=robot_fields.get("powered") is True,
        )
        self._set_text_pill(
            self.robot_enable_label,
            self._bool_text(robot_fields.get("enabled")),
            active=robot_fields.get("enabled") is True,
            enable_style=True,
        )

        specs = payload.get("camera_parameter_specs") or ()
        values = payload.get("camera_parameter_values") or {}
        self._rebuild_camera_parameters(tuple(specs), values if isinstance(values, dict) else {})
        actions = payload.get("camera_action_specs") or ()
        self._rebuild_camera_actions(tuple(actions))

    @staticmethod
    def _set_combo_text(combo: QComboBox, text: str) -> None:
        idx = combo.findData(text)
        if idx < 0:
            idx = combo.findText(text)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        else:
            combo.clear()
            combo.addItem(text, text)

    @staticmethod
    def _set_connection_pill(label: QLabel, connected: bool) -> None:
        label.setText("已连接" if connected else "未连接")
        label.setObjectName("deviceStatusPillOk" if connected else "deviceStatusPillWarn")
        DeviceManagementPage._repolish(label)

    @staticmethod
    def _set_text_pill(
        label: QLabel,
        text: str,
        *,
        active: bool,
        info: bool = False,
        enable_style: bool = False,
    ) -> None:
        label.setText(text)
        if active and enable_style:
            label.setObjectName("deviceStatusPillInfo")
        elif active:
            label.setObjectName("deviceStatusPillOk" if not info else "deviceStatusPillInfo")
        elif text in ("—", "未获取", "关闭"):
            label.setObjectName("deviceStatusPillMuted")
        else:
            label.setObjectName("deviceStatusPillWarn")
        DeviceManagementPage._repolish(label)

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)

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
            label.setObjectName("deviceFieldLabel")
            label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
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
            spin.setRange(
                int(spec.minimum if spec.minimum is not None else -999999),
                int(spec.maximum if spec.maximum is not None else 999999),
            )
            spin.setSingleStep(max(1, int(spec.step)))
            spin.setValue(int(value))
            return spin
        if spec.value_type == "float":
            spin = QDoubleSpinBox()
            spin.setRange(
                float(spec.minimum if spec.minimum is not None else -999999.0),
                float(spec.maximum if spec.maximum is not None else 999999.0),
            )
            spin.setSingleStep(float(spec.step))
            spin.setDecimals(3)
            spin.setValue(float(value))
            return spin
        return QLineEdit(str(value))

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

    def _rebuild_camera_actions(self, actions: tuple[DeviceActionSpec, ...]) -> None:
        while self.camera_action_grid.count():
            item = self.camera_action_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for index, action in enumerate(actions):
            tile = _action_tile(action.label, action.description or "执行相机动作", "deviceTileBlue")
            tile.clicked.connect(lambda _checked=False, key=action.key: self.cameraActionRequested.emit(key))
            self.camera_action_grid.addWidget(tile, index // 3, index % 3)
