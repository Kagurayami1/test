from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from welding_app.config import (
    DEFAULT_HARDWARE_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
    DEFAULT_HARDWARE_ROBOT_BACKEND,
    DEFAULT_HARDWARE_ROBOT_IP,
)
from welding_app.qml_bridge._list_model import DictListModel


class DeviceBridge(QObject):
    """Device, global-parameter, and report state exposed to QML."""

    deviceStateChanged = Signal()
    globalParamsChanged = Signal()
    actionRequested = Signal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self._robot_connected = False
        self._camera_connected = False
        self._robot_powered = False
        self._robot_enabled = False

        self.robotParameterModel = DictListModel(
            ("key", "label", "value"),
            [
                {"key": "backend", "label": "机器人后端", "value": DEFAULT_HARDWARE_ROBOT_BACKEND},
                {"key": "ip", "label": "机器人 IP", "value": DEFAULT_HARDWARE_ROBOT_IP},
            ],
        )
        self.cameraParameterModel = DictListModel(
            ("key", "label", "value"),
            [
                {"key": "backend", "label": "相机后端", "value": DEFAULT_HARDWARE_CAMERA_BACKEND},
                {"key": "device_index", "label": "设备索引", "value": str(DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX)},
            ],
        )
        self.deviceSummaryModel = DictListModel(
            ("key", "title", "value", "subtitle", "tone"),
            self._device_summary_rows(),
        )
        self.deviceActionModel = DictListModel(
            ("key", "title", "subtitle", "target", "tone"),
            [
                {"key": "robot-connect", "title": "连接机器人", "subtitle": DEFAULT_HARDWARE_ROBOT_IP, "target": "robot", "tone": "primary"},
                {"key": "robot-disconnect", "title": "断开机器人", "subtitle": "停止控制链路", "target": "robot", "tone": "warn"},
                {"key": "robot-power-on", "title": "机器人上电", "subtitle": "占位动作", "target": "robot", "tone": "primary"},
                {"key": "robot-enable", "title": "机器人使能", "subtitle": "占位动作", "target": "robot", "tone": "primary"},
                {"key": "camera-connect", "title": "连接相机", "subtitle": f"{DEFAULT_HARDWARE_CAMERA_BACKEND} / {DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX}", "target": "camera", "tone": "primary"},
                {"key": "camera-disconnect", "title": "断开相机", "subtitle": "停止采集", "target": "camera", "tone": "warn"},
                {"key": "camera-apply", "title": "应用参数", "subtitle": "写入占位配置", "target": "camera", "tone": "neutral"},
                {"key": "camera-capture", "title": "单帧采集", "subtitle": "调用后端动作入口", "target": "camera", "tone": "neutral"},
            ],
        )
        self.globalParamModel = DictListModel(
            ("key", "title", "description", "value", "unit", "icon", "accent", "editable"),
            [
                {"key": "arc_current", "title": "起弧电流", "description": "点焊起弧阶段的电流大小", "value": "220.0", "unit": "A", "icon": "I", "accent": "#ffeb3b", "editable": True},
                {"key": "arc_voltage", "title": "起弧电压", "description": "点焊起弧阶段的电压大小", "value": "24.0", "unit": "V", "icon": "V", "accent": "#ffffff", "editable": True},
                {"key": "weld_current", "title": "焊接电流", "description": "稳定焊接阶段的电流大小", "value": "220.0", "unit": "A", "icon": "I", "accent": "#ffeb3b", "editable": True},
                {"key": "weld_voltage", "title": "焊接电压", "description": "稳定焊接阶段的电压大小", "value": "23.5", "unit": "V", "icon": "V", "accent": "#ffffff", "editable": True},
                {"key": "weld_speed", "title": "焊接速度", "description": "焊枪沿焊缝移动的速度", "value": "8.0", "unit": "mm/s", "icon": ">>", "accent": "#81c784", "editable": True},
                {"key": "weave_freq", "title": "摆焊频率", "description": "摆焊动作的频率", "value": "2.0", "unit": "Hz", "icon": "~", "accent": "#ffffff", "editable": True},
                {"key": "spot_time", "title": "点焊时间", "description": "单点焊接的持续时间", "value": "0.50", "unit": "s", "icon": "T", "accent": "#e57373", "editable": True},
                {"key": "weave_amp", "title": "摆幅", "description": "摆焊动作的振幅", "value": "2.0", "unit": "mm", "icon": "<>", "accent": "#ffffff", "editable": True},
            ],
        )
        self.reportBarModel = DictListModel(
            ("key", "label", "lengthValue", "lengthPercent", "countValue", "countPercent"),
            [
                {"key": "flat", "label": "平焊缝", "lengthValue": "14.16", "lengthPercent": 81, "countValue": "21", "countPercent": 70},
                {"key": "vertical", "label": "立焊缝", "lengthValue": "3.23", "lengthPercent": 19, "countValue": "9", "countPercent": 30},
            ],
        )
        self.reportStatsModel = DictListModel(
            ("label", "value", "unit"),
            [
                {"label": "开机时长", "value": "108.1", "unit": "min"},
                {"label": "工作时长", "value": "78.3", "unit": "min"},
                {"label": "总工件数", "value": "102", "unit": "个"},
                {"label": "总焊缝数", "value": "30", "unit": "个"},
                {"label": "平焊缝", "value": "21", "unit": "个"},
                {"label": "立焊缝", "value": "9", "unit": "个"},
                {"label": "单层单道", "value": "30", "unit": "个"},
                {"label": "多层多道", "value": "0", "unit": "个"},
                {"label": "累计焊接长度", "value": "17.4", "unit": "m"},
                {"label": "起弧焊接时长", "value": "53.9", "unit": "min"},
                {"label": "燃弧率", "value": "68.8", "unit": "%"},
            ],
        )

    @Property(str, notify=deviceStateChanged)
    def robotConnectionStatus(self) -> str:
        return "已连接" if self._robot_connected else "未连接"

    @Property(str, notify=deviceStateChanged)
    def cameraConnectionStatus(self) -> str:
        return "已连接" if self._camera_connected else "未连接"

    @Property(str, notify=deviceStateChanged)
    def robotPowerStatus(self) -> str:
        return "已上电" if self._robot_powered else "未上电"

    @Property(str, notify=deviceStateChanged)
    def robotEnableStatus(self) -> str:
        return "已使能" if self._robot_enabled else "未使能"

    @Property(str, constant=True)
    def reportTitle(self) -> str:
        return "生产月报报表"

    @Slot(str)
    def requestAction(self, action: str) -> None:
        payload = {
            "robotBackend": DEFAULT_HARDWARE_ROBOT_BACKEND,
            "robotIp": DEFAULT_HARDWARE_ROBOT_IP,
            "cameraBackend": DEFAULT_HARDWARE_CAMERA_BACKEND,
            "cameraDeviceIndex": DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX,
        }
        self.actionRequested.emit(action, payload)

    @Slot(str, str)
    def setGlobalParamValue(self, key: str, value: str) -> None:
        for row_index, row in enumerate(self.globalParamModel.rows()):
            if row.get("key") == key:
                self.globalParamModel.update_row(row_index, {"value": value})
                self.globalParamsChanged.emit()
                return

    @Slot()
    def resetGlobalParams(self) -> None:
        defaults = {
            "arc_current": "220.0",
            "arc_voltage": "24.0",
            "weld_current": "220.0",
            "weld_voltage": "23.5",
            "weld_speed": "8.0",
            "weave_freq": "2.0",
            "spot_time": "0.50",
            "weave_amp": "2.0",
        }
        for row_index, row in enumerate(self.globalParamModel.rows()):
            key = str(row.get("key", ""))
            if key in defaults:
                self.globalParamModel.update_row(row_index, {"value": defaults[key]})
        self.globalParamsChanged.emit()

    @Slot(bool, bool, bool, bool)
    def updateDeviceState(
        self,
        robot_connected: bool,
        camera_connected: bool,
        robot_powered: bool,
        robot_enabled: bool,
    ) -> None:
        self._robot_connected = robot_connected
        self._camera_connected = camera_connected
        self._robot_powered = robot_powered
        self._robot_enabled = robot_enabled
        self.deviceSummaryModel.replace_rows(self._device_summary_rows())
        self.deviceStateChanged.emit()

    def _device_summary_rows(self) -> list[dict[str, str]]:
        return [
            {
                "key": "robot_connection",
                "title": "机器人连接",
                "value": "已连接" if self._robot_connected else "未连接",
                "subtitle": DEFAULT_HARDWARE_ROBOT_BACKEND,
                "tone": "ok" if self._robot_connected else "warn",
            },
            {
                "key": "robot_power",
                "title": "上电状态",
                "value": "已上电" if self._robot_powered else "未上电",
                "subtitle": DEFAULT_HARDWARE_ROBOT_IP,
                "tone": "ok" if self._robot_powered else "warn",
            },
            {
                "key": "robot_enable",
                "title": "使能状态",
                "value": "已使能" if self._robot_enabled else "未使能",
                "subtitle": "安全占位状态",
                "tone": "ok" if self._robot_enabled else "warn",
            },
            {
                "key": "camera_connection",
                "title": "相机连接",
                "value": "已连接" if self._camera_connected else "未连接",
                "subtitle": f"{DEFAULT_HARDWARE_CAMERA_BACKEND} / index {DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX}",
                "tone": "ok" if self._camera_connected else "warn",
            },
        ]
