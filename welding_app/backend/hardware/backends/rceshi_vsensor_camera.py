"""VSensor camera — logic aligned with ``3d_reconstruction/recon_gui/core/hardware_service.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from welding_app.config import SDK_ROOT

from ..base import CameraBackend
from ..exceptions import HardwareError, NotConnectedError
from ..native_env import prepend_bundle_search_path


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
        sdk.SetCaptureMode(sdk.MODE_VIEW)
        if save_ret != 0:
            raise HardwareError(f"保存 PCD 失败: {save_ret}")
        return output_path.resolve()
