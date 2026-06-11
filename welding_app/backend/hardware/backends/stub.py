"""Placeholder backends — no vendor SDK; safe for wiring UI and simulation-only paths."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from ..base import CameraBackend, RobotBackend
from ..exceptions import NotConnectedError, SDKNotIntegratedError
from ..types import DeviceParameterSpec, Pose6


class StubRobotBackend(RobotBackend):
    key = "stub_robot"
    label = "占位机器人（无 SDK）"

    def __init__(self, **_kwargs: Any) -> None:
        self._connected = False

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def get_tcp_pose(self) -> Pose6:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")
        return Pose6.zeros()

    def move_joint_positions(self, radians: Sequence[float]) -> None:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")
        _ = radians

    def emergency_stop(self) -> None:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")

    def power_on(self) -> None:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")

    def power_off(self) -> None:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")

    def enable_robot(self) -> None:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")

    def disable_robot(self) -> None:
        if not self._connected:
            raise NotConnectedError("stub_robot 未连接")


class StubCameraBackend(CameraBackend):
    key = "stub_camera"
    label = "占位相机（未接入 SDK）"

    def __init__(self, **_kwargs: Any) -> None:
        self._connected = False
        self._params: dict[str, Any] = {
            "exposure_ms": 12.0,
            "gain": 1,
            "project_light": 80,
            "z_min": 0.0,
            "z_max": 1200.0,
            "hdr_enabled": False,
            "hdr_exposure_1": 8.0,
            "hdr_exposure_2": 24.0,
            "user_setting_mode": 0,
            "downsampling_enabled": False,
            "scan_interval": 0,
            "laser_hover_position": 0,
            "algo_mode": 0,
            "hole_filling_enabled": False,
            "hole_filling_model": 0,
            "outlier_enabled": False,
            "outlier_window": 3,
            "outlier_threshold": 1.0,
            "filter1_enabled": False,
            "filter1_window": 3,
            "filter1_threshold": 1.0,
            "filter2_enabled": False,
            "filter2_threshold": 1.0,
            "filter3_enabled": False,
            "filter3_threshold": 1.0,
            "filter4_enabled": False,
            "filter4_cut_level": 1,
            "filter5_enabled": False,
            "filter5_threshold": 1.0,
            "roi_enabled": False,
            "roi_offset_x": 0,
            "roi_offset_y": 0,
            "roi_width": 640,
            "roi_height": 480,
            "light_model": 0,
            "capture_mode": 0,
            "reconstruction_mode": 0,
            "external_trigger_enabled": False,
            "external_trigger_delay": 0.0,
            "external_trigger_type": 0,
            "cloud_buffer_num": 4,
        }

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def capture_point_cloud_pcd(self, output_path: Path) -> Path:
        if not self._connected:
            raise NotConnectedError("stub_camera 未连接")
        raise SDKNotIntegratedError(
            "stub_camera 未接入真实相机 SDK；请在 hardware.backends 下新增厂商实现。"
        )

    def parameter_specs(self) -> Sequence[DeviceParameterSpec]:
        return (
            DeviceParameterSpec("exposure_ms", "曝光时间", "float", 12.0, 0.1, 200.0, 0.1, "ms"),
            DeviceParameterSpec("gain", "模拟增益", "int", 1, 0, 24, 1),
            DeviceParameterSpec("project_light", "投影亮度", "int", 80, 0, 255, 1),
            DeviceParameterSpec("z_min", "Z最小值", "float", 0.0, -5000.0, 5000.0, 1.0, "mm"),
            DeviceParameterSpec("z_max", "Z最大值", "float", 1200.0, -5000.0, 5000.0, 1.0, "mm"),
            DeviceParameterSpec("hdr_enabled", "HDR", "bool", False),
            DeviceParameterSpec("hdr_exposure_1", "HDR曝光1", "float", 8.0, 0.1, 200.0, 0.1, "ms"),
            DeviceParameterSpec("hdr_exposure_2", "HDR曝光2", "float", 24.0, 0.1, 200.0, 0.1, "ms"),
            DeviceParameterSpec("user_setting_mode", "参数组", "int", 0, 0, 8, 1),
            DeviceParameterSpec("downsampling_enabled", "降采样", "bool", False),
            DeviceParameterSpec("scan_interval", "扫描间隔", "int", 0, 0, 10, 1),
            DeviceParameterSpec("laser_hover_position", "激光悬停", "int", 0, 0, 10000, 1),
            DeviceParameterSpec("algo_mode", "算法模式", "choice", 0, choices=((0, "模式0"), (1, "模式1"), (2, "模式2"))),
            DeviceParameterSpec("hole_filling_enabled", "孔洞填充", "bool", False),
            DeviceParameterSpec("hole_filling_model", "孔洞模型", "int", 0, 0, 8, 1),
            DeviceParameterSpec("outlier_enabled", "离群点检测", "bool", False),
            DeviceParameterSpec("outlier_window", "离群窗口", "int", 3, 1, 99, 1),
            DeviceParameterSpec("outlier_threshold", "离群阈值", "float", 1.0, 0.0, 9999.0, 0.1),
            DeviceParameterSpec("filter1_enabled", "滤波1", "bool", False),
            DeviceParameterSpec("filter1_window", "滤波1窗口", "int", 3, 1, 99, 1),
            DeviceParameterSpec("filter1_threshold", "滤波1参数", "float", 1.0, 0.0, 9999.0, 0.1),
            DeviceParameterSpec("filter2_enabled", "滤波2", "bool", False),
            DeviceParameterSpec("filter2_threshold", "滤波2参数", "float", 1.0, 0.0, 9999.0, 0.1),
            DeviceParameterSpec("filter3_enabled", "滤波3", "bool", False),
            DeviceParameterSpec("filter3_threshold", "滤波3参数", "float", 1.0, 0.0, 9999.0, 0.1),
            DeviceParameterSpec("filter4_enabled", "滤波4", "bool", False),
            DeviceParameterSpec("filter4_cut_level", "滤波4等级", "int", 1, 0, 16, 1),
            DeviceParameterSpec("filter5_enabled", "滤波5", "bool", False),
            DeviceParameterSpec("filter5_threshold", "滤波5参数", "float", 1.0, 0.0, 9999.0, 0.1),
            DeviceParameterSpec("roi_enabled", "ROI", "bool", False),
            DeviceParameterSpec("roi_offset_x", "ROI X", "int", 0, 0, 20000, 1),
            DeviceParameterSpec("roi_offset_y", "ROI Y", "int", 0, 0, 20000, 1),
            DeviceParameterSpec("roi_width", "ROI 宽", "int", 640, 1, 20000, 1),
            DeviceParameterSpec("roi_height", "ROI 高", "int", 480, 1, 20000, 1),
            DeviceParameterSpec("light_model", "光源模式", "choice", 0, choices=((0, "模式0"), (1, "模式1"), (2, "模式2"))),
            DeviceParameterSpec("capture_mode", "采集模式", "choice", 0, choices=((0, "模式0"), (1, "模式1"))),
            DeviceParameterSpec("reconstruction_mode", "重建模式", "choice", 0, choices=((0, "模式0"), (1, "模式1"))),
            DeviceParameterSpec("external_trigger_enabled", "外触发", "bool", False),
            DeviceParameterSpec("external_trigger_delay", "触发延迟", "float", 0.0, 0.0, 60000.0, 0.1, "ms"),
            DeviceParameterSpec("external_trigger_type", "触发类型", "choice", 0, choices=((0, "类型0"), (1, "类型1"), (2, "类型2"))),
            DeviceParameterSpec("cloud_buffer_num", "点云缓存", "int", 4, 1, 128, 1),
        )

    def get_parameter_values(self) -> Mapping[str, Any]:
        return dict(self._params)

    def set_parameter_values(self, values: Mapping[str, Any]) -> None:
        if not self._connected:
            raise NotConnectedError("stub_camera 未连接")
        for key in self._params:
            if key in values:
                self._params[key] = values[key]
