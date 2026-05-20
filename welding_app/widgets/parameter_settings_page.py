from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


@dataclass(frozen=True)
class _NavCategory:
    key: str
    icon: str
    title: str
    subtitle: str


@dataclass(frozen=True)
class _ParamSpec:
    key: str
    title: str
    description: str
    unit: str
    default: float
    minimum: float
    maximum: float
    decimals: int
    icon: str
    accent: str


_NAV_CATEGORIES: tuple[_NavCategory, ...] = (
    _NavCategory("system", "⚙", "系统参数", "姿态 / 温度"),
    _NavCategory("calibration", "📐", "标定参数", "机器人 / 相机"),
    _NavCategory("workpiece", "📦", "工件参数", "姿态 / 零件"),
    _NavCategory("welding", "🔥", "焊接参数", "焊接 / 点焊"),
    _NavCategory("safety", "🛡", "安全参数", "限位 / 急停"),
    _NavCategory("other", "⋯", "其他设置", "日志 / 界面"),
)

_WELDING_PARAMS: tuple[_ParamSpec, ...] = (
    _ParamSpec("arc_current", "起弧电流", "点焊起弧阶段的电流大小", "A", 220.0, 0, 500, 1, "⚡", "#3b9eff"),
    _ParamSpec("arc_voltage", "起弧电压", "点焊起弧阶段的电压大小", "V", 24.0, 0, 60, 1, "V", "#a78bfa"),
    _ParamSpec("weld_current", "焊接电流", "稳定焊接阶段的电流大小", "A", 220.0, 0, 500, 1, "⚡", "#38bdf8"),
    _ParamSpec("weld_voltage", "焊接电压", "稳定焊接阶段的电压大小", "V", 23.5, 0, 60, 1, "V", "#c084fc"),
    _ParamSpec("weld_speed", "焊接速度", "焊枪沿焊缝移动的速度", "mm/s", 8.0, 0.1, 50, 1, "»", "#34d399"),
    _ParamSpec("weave_freq", "摆焊频率", "摆焊动作的频率", "Hz", 2.0, 0, 20, 1, "〜", "#fbbf24"),
    _ParamSpec("spot_time", "点焊时间", "单点焊接的持续时间", "s", 0.5, 0, 30, 2, "⏱", "#fb923c"),
    _ParamSpec("weave_amp", "摆幅", "摆焊动作的振幅", "mm", 2.0, 0, 20, 1, "↔", "#f472b6"),
)

_WELDING_DEFAULTS: dict[str, float] = {p.key: p.default for p in _WELDING_PARAMS}


class _SettingsNavButton(QPushButton):
    def __init__(self, category: _NavCategory) -> None:
        super().__init__()
        self.category_key = category.key
        self.setObjectName("settingsNavItem")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setText(f"{category.icon}  {category.title}\n{category.subtitle}")


class _ParamCard(QFrame):
    def __init__(self, spec: _ParamSpec) -> None:
        super().__init__()
        self.spec = spec
        self.setObjectName("settingsParamCard")

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 14, 14, 14)
        row.setSpacing(12)

        icon = QLabel(spec.icon)
        icon.setObjectName("settingsParamIcon")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setFixedSize(40, 40)
        icon.setStyleSheet(
            f"background-color: {spec.accent}22; color: {spec.accent};"
            "border-radius: 20px; font-size: 16px; font-weight: 700;"
        )

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        title = QLabel(spec.title)
        title.setObjectName("settingsParamTitle")
        desc = QLabel(spec.description)
        desc.setObjectName("settingsParamDesc")
        desc.setWordWrap(True)
        text_col.addWidget(title)
        text_col.addWidget(desc)

        value_col = QHBoxLayout()
        value_col.setSpacing(6)
        self.spin = QDoubleSpinBox()
        self.spin.setObjectName("settingsParamSpin")
        self.spin.setRange(spec.minimum, spec.maximum)
        self.spin.setDecimals(spec.decimals)
        self.spin.setValue(spec.default)
        self.spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.spin.setFixedWidth(88)
        unit = QLabel(spec.unit)
        unit.setObjectName("settingsParamUnit")
        unit.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        value_col.addWidget(self.spin)
        value_col.addWidget(unit)

        row.addWidget(icon)
        row.addLayout(text_col, stretch=1)
        row.addLayout(value_col)


class _WeldingParamsPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._cards: dict[str, _ParamCard] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        header.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        icon = QLabel("🔥")
        icon.setObjectName("settingsPanelIcon")
        title = QLabel("焊接参数")
        title.setObjectName("settingsPanelTitle")
        title_row.addWidget(icon)
        title_row.addWidget(title)
        title_row.addStretch(1)
        subtitle = QLabel("配置焊接电流、电压、速度及摆焊相关工艺参数")
        subtitle.setObjectName("settingsPanelSubtitle")
        subtitle.setWordWrap(True)
        title_col.addLayout(title_row)
        title_col.addWidget(subtitle)

        restore_btn = QPushButton("↺  恢复默认")
        restore_btn.setObjectName("settingsGhostButton")
        restore_btn.clicked.connect(self._restore_defaults)
        save_btn = QPushButton("💾  保存设置")
        save_btn.setObjectName("settingsPrimaryButton")
        save_btn.clicked.connect(self._save_settings)

        header.addLayout(title_col, stretch=1)
        header.addWidget(restore_btn)
        header.addWidget(save_btn)
        layout.addLayout(header)

        list_title = QLabel("参数列表")
        list_title.setObjectName("settingsListTitle")
        layout.addWidget(list_title)

        grid_host = QWidget()
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        for index, spec in enumerate(_WELDING_PARAMS):
            card = _ParamCard(spec)
            self._cards[spec.key] = card
            row, col = divmod(index, 2)
            grid.addWidget(card, row, col)
        layout.addWidget(grid_host)

        info = QFrame()
        info.setObjectName("settingsInfoBox")
        info_layout = QHBoxLayout(info)
        info_layout.setContentsMargins(14, 12, 14, 12)
        info_layout.setSpacing(10)
        info_icon = QLabel("ℹ")
        info_icon.setObjectName("settingsInfoIcon")
        info_icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        info_text = QLabel(
            "参数说明：修改焊接参数后请点击「保存设置」生效。建议在试焊件上验证参数后再用于正式生产，"
            "确保焊接质量与设备安全。"
        )
        info_text.setObjectName("settingsInfoText")
        info_text.setWordWrap(True)
        info_layout.addWidget(info_icon)
        info_layout.addWidget(info_text, stretch=1)
        layout.addWidget(info)
        layout.addStretch(1)

    def _restore_defaults(self) -> None:
        for key, card in self._cards.items():
            card.spin.setValue(_WELDING_DEFAULTS[key])

    def _save_settings(self) -> None:
        pass


class _PlaceholderPanel(QWidget):
    def __init__(self, category: _NavCategory) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        icon = QLabel(category.icon)
        icon.setObjectName("settingsPanelIcon")
        title = QLabel(category.title)
        title.setObjectName("settingsPanelTitle")
        title_row.addWidget(icon)
        title_row.addWidget(title)
        title_row.addStretch(1)
        layout.addLayout(title_row)

        hint = QLabel(f"{category.title}配置项开发中，当前版本请使用「焊接参数」页。")
        hint.setObjectName("settingsPanelSubtitle")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)


class ParameterSettingsPage(QWidget):
    """参数设置：侧栏分类 + 卡片式工艺参数（参考设计稿）。"""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("pageShell")

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())
        root.addWidget(self._build_content(), stretch=1)
        self._switch_category("welding")

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("settingsSidebar")
        sidebar.setFixedWidth(248)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 18, 14, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.addWidget(QLabel("⚙"))
        head.itemAt(0).widget().setStyleSheet("font-size: 18px;")
        head_title = QLabel("系统设置")
        head_title.setObjectName("settingsSidebarTitle")
        head.addWidget(head_title)
        head.addStretch(1)
        layout.addLayout(head)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: list[_SettingsNavButton] = []

        for category in _NAV_CATEGORIES:
            btn = _SettingsNavButton(category)
            btn.clicked.connect(lambda _checked=False, k=category.key: self._switch_category(k))
            self._nav_group.addButton(btn)
            layout.addWidget(btn)
            self._nav_buttons.append(btn)

        layout.addStretch(1)

        deco = QLabel("⚙")
        deco.setObjectName("settingsSidebarDeco")
        deco.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(deco)
        return sidebar

    def _build_content(self) -> QFrame:
        shell = QFrame()
        shell.setObjectName("settingsContentShell")
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._stack = QStackedWidget()
        self._stack.setObjectName("settingsStack")
        self._panels: dict[str, QWidget] = {}

        for category in _NAV_CATEGORIES:
            if category.key == "welding":
                panel = _WeldingParamsPanel()
            else:
                panel = _PlaceholderPanel(category)
            self._panels[category.key] = panel
            self._stack.addWidget(panel)

        scroll = QScrollArea()
        scroll.setObjectName("settingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._stack)
        layout.addWidget(scroll)
        return shell

    def _switch_category(self, key: str) -> None:
        for btn in self._nav_buttons:
            active = btn.category_key == key
            btn.setChecked(active)
            btn.setObjectName("settingsNavItemActive" if active else "settingsNavItem")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        index = next(i for i, c in enumerate(_NAV_CATEGORIES) if c.key == key)
        self._stack.setCurrentIndex(index)
