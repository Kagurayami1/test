"""VSensor camera — logic aligned with ``3d_reconstruction/recon_gui/core/hardware_service.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Mapping, Sequence

from welding_app.config import (
    GLOBAL_CAMERA_CAPTURE_DEPTH,
    GLOBAL_CAMERA_CAPTURE_GRAY,
    GLOBAL_CAMERA_CAPTURE_RGB,
    SDK_ROOT,
)

from ..base import CameraBackend
from ..exceptions import HardwareError, NotConnectedError
from ..native_env import prepend_bundle_search_path
from ..types import DeviceParameterSpec


def vsensor_bundle_dir() -> Path:
    return SDK_ROOT / "cameras" / "vsensor"


class RceshiVsensorCameraBackend(CameraBackend):
    """Loads ``sdk/cameras/vsensor/VSensorSDK.py`` + ``VSensorSDK.dll``; capture matches HardwareService."""

    key = "rceshi_vsensor"
    label = "VSensor 结构光（与 3d_reconstruction/rceshi 同款 Python 封装）"

    def __init__(
        self,
        *,
        device_index: int = 0,
        default_exposure_ms: float | None = None,
        **_kwargs: Any,
    ) -> None:
        _ = _kwargs
        self._device_index = device_index
        self._default_exposure_ms = default_exposure_ms
        self._vs: Any = None
        self._connected = False
        self._last_connected_label = ""
        self._params: dict[str, Any] = {
            "exposure_ms": float(default_exposure_ms) if default_exposure_ms is not None else 12.0,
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

    @property
    def last_connected_endpoint(self) -> str:
        """最近一次成功 ``connect()`` 的设备描述（厂商 ``名称@地址``）。"""
        return self._last_connected_label

    def _load_sdk_module(self) -> Any:
        bundle = vsensor_bundle_dir()
        if not bundle.is_dir():
            raise HardwareError(f"VSensor 资源目录不存在: {bundle}")
        py_file = bundle / "VSensorSDK.py"
        if not py_file.is_file():
            raise HardwareError(f"未找到 VSensorSDK.py: {py_file}")
        dll = bundle / "VSensorSDK.dll"
        if not dll.is_file():
            raise HardwareError(
                f"未找到 VSensorSDK.dll（请与 VSensorSDK.py 放在同一目录）: {dll}"
            )
        prepend_bundle_search_path(bundle)
        spec = importlib.util.spec_from_file_location("vendor_vsensor_sdk", py_file)
        if spec is None or spec.loader is None:
            raise HardwareError("无法解析 VSensorSDK.py 模块规格")
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
            mod._Init()
        except Exception as exc:  # noqa: BLE001
            raise HardwareError(f"加载 VSensor 原生 SDK 失败: {exc}") from exc
        return mod

    @staticmethod
    def _explain_camera_error_code(code: int) -> str:
        known = {
            -100: "no device found / device not connected",
            -101: "failed to send instruction",
            -102: "failed to receive instruction",
            -105: "jumbo frame not enabled",
            -106: "gigabit link check failed",
            -107: "USB 3.0 link check failed",
            -120: "network initialization failed",
            -121: "network send failed",
            -122: "network receive failed",
            -126: "serial port initialization failed",
            -127: "serial port send failed",
            -128: "serial port receive failed",
        }
        return known.get(code, "unknown error")

    def connect(self) -> None:
        sdk = self._vs if self._vs is not None else self._load_sdk_module()
        self._vs = sdk

        devices = sdk.GetDeviceList()
        list_err = sdk.GetLastError()
        if list_err != 0:
            msg = self._explain_camera_error_code(list_err)
            raise HardwareError(f"相机枚举失败: {list_err} ({msg})")
        if not devices:
            raise HardwareError(
                "未发现相机设备，请检查供电、网线/USB、网卡与驱动。"
            )

        device_index = self._device_index
        if device_index < 0 or device_index >= len(devices):
            device_index = 0

        ret = sdk.DeviceConnect(device_index)
        if ret != 0:
            msg = self._explain_camera_error_code(ret)
            device_summary = ", ".join(
                f"{idx}:{dev.GetCameraName()}@{dev.GetAddress()}" for idx, dev in enumerate(devices)
            )
            raise HardwareError(
                f"相机连接失败: {ret} ({msg})。已发现设备: [{device_summary}]"
            )

        init_ret = sdk.DeviceParameterInit()
        if init_ret != 0:
            sdk.DeviceUnInit()
            msg = self._explain_camera_error_code(init_ret)
            raise HardwareError(f"相机参数初始化失败: {init_ret} ({msg})")
        self._connected = True
        try:
            dev = devices[device_index]
            self._last_connected_label = f"{dev.GetCameraName()}@{dev.GetAddress()}"
        except Exception:
            self._last_connected_label = f"索引{device_index}"

    def disconnect(self) -> None:
        if self._vs is not None and self._connected:
            try:
                self._vs.DeviceUnInit()
            except Exception:
                pass
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def capture_point_cloud_pcd(self, output_path: Path) -> Path:
        """Capture one frame and save PCD（曝光见构造函数 ``default_exposure_ms``）。"""
        if not self._connected or self._vs is None:
            raise NotConnectedError("rceshi_vsensor 未连接")

        exp = self._default_exposure_ms
        sdk = self._vs
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        init_ret = sdk.DeviceParameterInit()
        if isinstance(init_ret, int) and init_ret != 0:
            msg = self._explain_camera_error_code(init_ret)
            raise HardwareError(f"相机参数初始化失败: {init_ret} ({msg})")

        if exp is not None:
            er = sdk.SetExposureTime(float(exp))
            if isinstance(er, int) and er != 0:
                raise HardwareError(f"设置曝光失败: {er}")

        sdk.SetCaptureMode(sdk.MODE_CAPTURE)
        result = sdk.VSensorResult()
        result = sdk.SingleRestruction(result, sdk.OUTPUT_MODE_ALL)
        err_code = sdk.GetLastError()
        if err_code != 0:
            sdk.SetCaptureMode(sdk.MODE_VIEW)
            raise HardwareError(f"采集失败，错误码: {err_code}")
        if getattr(result, "nPointNum", 0) <= 0:
            sdk.SetCaptureMode(sdk.MODE_VIEW)
            raise HardwareError("采集结果为空点云。")

        save_ret = sdk.Save3DCloud(str(output_path), result, sdk.POINT_TYPR_DISORDER)
        if save_ret != 0:
            sdk.SetCaptureMode(sdk.MODE_VIEW)
            raise HardwareError(f"保存 PCD 失败: {save_ret}")
        self._save_capture_sidecar_images(sdk, result)
        sdk.SetCaptureMode(sdk.MODE_VIEW)
        return output_path.resolve()

    @staticmethod
    def _save_capture_sidecar_images(sdk: Any, result: Any) -> None:
        """Save RGB / gray / depth frames for geometry-view context menu (best-effort)."""
        for path, saver, args in (
            (GLOBAL_CAMERA_CAPTURE_RGB, sdk.SaveRGBMap, ()),
            (GLOBAL_CAMERA_CAPTURE_GRAY, sdk.SaveGrayMap, (sdk.GRAY_TYPR_UNCORRECT,)),
            (GLOBAL_CAMERA_CAPTURE_DEPTH, sdk.SaveDepthMap, ()),
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                ret = saver(str(path), result, *args) if args else saver(str(path), result)
                if isinstance(ret, int) and ret != 0:
                    continue
            except Exception:
                continue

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
        values = dict(self._params)
        if not self._connected or self._vs is None:
            return values
        sdk = self._vs
        try:
            values["exposure_ms"] = float(sdk.GetExposureTime())
            err = sdk.GetLastError()
            if err != 0:
                values["exposure_ms"] = self._params["exposure_ms"]
        except Exception:
            pass
        try:
            values["gain"] = int(sdk.GetAnalogGain2())
            err = sdk.GetLastError()
            if err != 0:
                values["gain"] = self._params["gain"]
        except Exception:
            pass
        try:
            zmin, zmax = sdk.GetZaxisRange()
            err = sdk.GetLastError()
            if err == 0:
                values["z_min"] = float(zmin)
                values["z_max"] = float(zmax)
        except Exception:
            pass
        try:
            values["user_setting_mode"] = int(sdk.GetUserSettingMode())
            err = sdk.GetLastError()
            if err != 0:
                values["user_setting_mode"] = self._params["user_setting_mode"]
        except Exception:
            pass
        try:
            h1, h2 = sdk.GetHDR()
            err = sdk.GetLastError()
            if err == 0:
                values["hdr_exposure_1"] = float(h1)
                values["hdr_exposure_2"] = float(h2)
        except Exception:
            pass
        return values

    def set_parameter_values(self, values: Mapping[str, Any]) -> None:
        if not self._connected or self._vs is None:
            raise NotConnectedError("rceshi_vsensor 未连接")
        sdk = self._vs
        merged = dict(self._params)
        merged.update(values)

        def _check(ret: object, label: str) -> None:
            if isinstance(ret, int) and ret != 0:
                raise HardwareError(f"{label}失败: {ret}")

        if "exposure_ms" in values:
            _check(sdk.SetExposureTime(float(merged["exposure_ms"])), "设置曝光")
        if "gain" in values:
            _check(sdk.SetAnalogGain2(int(merged["gain"])), "设置模拟增益")
        if "project_light" in values:
            _check(sdk.SetProjectLight(int(merged["project_light"])), "设置投影亮度")
        if "z_min" in values or "z_max" in values:
            _check(sdk.SetZaxisRange(float(merged["z_min"]), float(merged["z_max"])), "设置 Z 范围")
        if {"hdr_enabled", "hdr_exposure_1", "hdr_exposure_2"} & set(values):
            _check(
                sdk.SetHDR(
                    float(merged["hdr_exposure_1"]),
                    float(merged["hdr_exposure_2"]),
                    bool(merged["hdr_enabled"]),
                ),
                "设置 HDR",
            )
        if "user_setting_mode" in values:
            _check(sdk.SetUserSettingMode(int(merged["user_setting_mode"])), "设置参数组")
        if "downsampling_enabled" in values:
            _check(sdk.SetDownsampling(bool(merged["downsampling_enabled"])), "设置降采样")
        if "scan_interval" in values:
            _check(sdk.SetScanTimeInterval(int(merged["scan_interval"])), "设置扫描间隔")
        if "laser_hover_position" in values:
            _check(sdk.SetLaserHoverPosition(int(merged["laser_hover_position"])), "设置激光悬停")
        if "algo_mode" in values:
            _check(sdk.SetAlgoMode(int(merged["algo_mode"])), "设置算法模式")
        if {"hole_filling_enabled", "hole_filling_model"} & set(values):
            _check(
                sdk.SetHoleFilling(int(merged["hole_filling_model"]), bool(merged["hole_filling_enabled"])),
                "设置孔洞填充",
            )
        if {"outlier_enabled", "outlier_window", "outlier_threshold"} & set(values):
            _check(
                sdk.SetOutlierDetect(
                    int(merged["outlier_window"]),
                    float(merged["outlier_threshold"]),
                    bool(merged["outlier_enabled"]),
                ),
                "设置离群点检测",
            )
        if {"filter1_enabled", "filter1_window", "filter1_threshold"} & set(values):
            _check(
                sdk.SetFilter1(
                    int(merged["filter1_window"]),
                    float(merged["filter1_threshold"]),
                    bool(merged["filter1_enabled"]),
                ),
                "设置滤波1",
            )
        if {"filter2_enabled", "filter2_threshold"} & set(values):
            _check(sdk.SetFilter2(float(merged["filter2_threshold"]), bool(merged["filter2_enabled"])), "设置滤波2")
        if {"filter3_enabled", "filter3_threshold"} & set(values):
            _check(sdk.SetFilter3(float(merged["filter3_threshold"]), bool(merged["filter3_enabled"])), "设置滤波3")
        if {"filter4_enabled", "filter4_cut_level"} & set(values):
            _check(sdk.SetFilter4(int(merged["filter4_cut_level"]), bool(merged["filter4_enabled"])), "设置滤波4")
        if {"filter5_enabled", "filter5_threshold"} & set(values):
            _check(sdk.SetFilter5(float(merged["filter5_threshold"]), bool(merged["filter5_enabled"])), "设置滤波5")
        if {"roi_enabled", "roi_offset_x", "roi_offset_y", "roi_width", "roi_height"} & set(values):
            _check(
                sdk.SetROI(
                    int(merged["roi_offset_x"]),
                    int(merged["roi_offset_y"]),
                    int(merged["roi_width"]),
                    int(merged["roi_height"]),
                    bool(merged["roi_enabled"]),
                ),
                "设置 ROI",
            )
        if "light_model" in values:
            _check(sdk.SetLight(int(merged["light_model"])), "设置光源模式")
        if "capture_mode" in values:
            _check(sdk.SetCaptureMode(int(merged["capture_mode"])), "设置采集模式")
        if "reconstruction_mode" in values:
            _check(sdk.SetRestructionMode(int(merged["reconstruction_mode"])), "设置重建模式")
        if "external_trigger_enabled" in values:
            _check(sdk.SetExternalTriggerMode(bool(merged["external_trigger_enabled"])), "设置外触发")
        if "external_trigger_delay" in values:
            _check(sdk.SetExternalTriggerDelay(float(merged["external_trigger_delay"])), "设置触发延迟")
        if "external_trigger_type" in values:
            _check(sdk.SetExternalTriggerType(int(merged["external_trigger_type"])), "设置触发类型")
        if "cloud_buffer_num" in values:
            _check(sdk.SetCloudBufferNum(int(merged["cloud_buffer_num"])), "设置点云缓存")
        self._params.update(merged)
