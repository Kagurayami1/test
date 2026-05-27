"""RVC-M binocular camera backend.

This adapter keeps the project-level camera contract small while preserving the
important lifecycle behavior from the standalone camera workbench: initialize the
PyRVC SDK once per session, open the protective cover before capture, close it on
disconnect, and call ``SystemShutdown`` during cleanup.
"""

from __future__ import annotations

import importlib
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import numpy as np

from welding_app.config import (
    GLOBAL_CAMERA_CAPTURE_DEPTH,
    GLOBAL_CAMERA_CAPTURE_GRAY,
    GLOBAL_CAMERA_CAPTURE_RGB,
)

from ..base import CameraBackend
from ..exceptions import HardwareError, NotConnectedError
from ..types import DeviceActionSpec, DeviceParameterSpec


def _constant(sdk: Any, name: str, default: Any) -> Any:
    return getattr(sdk, name, default)


class RvcCameraBackend(CameraBackend):
    """PyRVC / RVC-M camera backend with point-cloud capture to project PCD."""

    key = "rvc"
    label = "RVC-M 双目相机（PyRVC）"

    def __init__(
        self,
        *,
        device_index: int = 0,
        sdk: Any | None = None,
        **_kwargs: Any,
    ) -> None:
        _ = _kwargs
        self._device_index = int(device_index)
        self._sdk = sdk
        self._device: Any = None
        self._camera: Any = None
        self._options: Any = None
        self._connected = False
        self._last_connected_label = ""
        self._params: dict[str, Any] = {}

    @property
    def last_connected_endpoint(self) -> str:
        return self._last_connected_label

    def _load_sdk(self) -> Any:
        if self._sdk is not None:
            return self._sdk
        try:
            self._sdk = importlib.import_module("PyRVC")
        except ModuleNotFoundError as exc:
            raise HardwareError(
                "未找到 PyRVC。请用 qiyu conda 环境启动软件，并确认 RVC SDK Python 包已安装。"
            ) from exc
        return self._sdk

    def _ensure_system(self) -> bool:
        sdk = self._load_sdk()
        is_inited = getattr(sdk, "SystemIsInited", None)
        if is_inited is not None:
            try:
                if is_inited():
                    return True
            except Exception:
                pass
        return bool(sdk.SystemInit())

    def connect(self) -> None:
        sdk = self._load_sdk()
        if not self._ensure_system():
            raise HardwareError("RVC SDK 初始化失败")

        count, devices = sdk.SystemListDevices(_constant(sdk, "All", 0))
        if int(count) <= 0:
            raise HardwareError("未发现 RVC 相机设备")
        index = self._device_index
        if index < 0 or index >= int(count):
            index = 0

        self._device = devices[index]
        self._camera = sdk.X2.Create(self._device)
        if not self._camera or not self._camera.IsValid() or not self._camera.Open():
            self._camera = None
            self._device = None
            self._connected = False
            raise HardwareError(self._last_error_message() or "RVC 相机打开失败")

        self._options = sdk.X2_CaptureOptions()
        self._load_device_capture_options()
        self._ensure_supported_capture_mode()
        self._open_protective_cover()
        self._connected = True
        self._last_connected_label = self._device_label(index)

    def disconnect(self) -> None:
        camera = self._camera
        if camera is not None:
            self._close_protective_cover_if_needed()
            try:
                camera.Close()
            except Exception:
                pass
        sdk = self._sdk
        if sdk is not None:
            try:
                sdk.SystemShutdown()
            except Exception:
                pass
        self._connected = False
        self._camera = None
        self._device = None

    def is_connected(self) -> bool:
        if not self._connected or self._camera is None:
            return False
        is_open = getattr(self._camera, "IsOpen", None)
        if is_open is None:
            return True
        try:
            return bool(is_open())
        except Exception:
            return False

    def capture_point_cloud_pcd(self, output_path: Path) -> Path:
        if not self.is_connected() or self._camera is None:
            raise NotConnectedError("RVC 相机未连接")
        if self._options is None:
            self._options = self._load_sdk().X2_CaptureOptions()
            self._ensure_supported_capture_mode()

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._open_protective_cover()

        captured = self._capture_with_mode_fallback()
        if not captured:
            raise HardwareError(self._last_error_message() or f"RVC 采集失败: {self._last_error_code()}")

        with tempfile.TemporaryDirectory(prefix="rvc_capture_") as tmp:
            tmp_dir = Path(tmp)
            ply_path = tmp_dir / "cloud.ply"
            sidecars = {
                "gray": tmp_dir / "gray.bmp",
                "depth": tmp_dir / "depth.png",
                "rgb": tmp_dir / "rgb.bmp",
            }
            return_codes = self._save_capture_outputs(ply_path, sidecars)
            if return_codes["cloud"] != 0 or not ply_path.is_file():
                raise HardwareError("RVC 点云保存失败")
            _convert_ascii_ply_to_pcd(ply_path, output_path)
            self._copy_sidecar(sidecars["rgb"], GLOBAL_CAMERA_CAPTURE_RGB)
            self._copy_sidecar(sidecars["gray"], GLOBAL_CAMERA_CAPTURE_GRAY)
            self._copy_sidecar(sidecars["depth"], GLOBAL_CAMERA_CAPTURE_DEPTH)

        return output_path.resolve()

    def status_fields(self) -> Mapping[str, Any]:
        fields: dict[str, Any] = {
            "connected": self.is_connected(),
            "endpoint": self._last_connected_label,
        }
        if self._camera is not None:
            fields["protective_cover"] = self._protective_cover_status_key()
        return fields

    def parameter_specs(self) -> Sequence[DeviceParameterSpec]:
        sdk = self._sdk
        if sdk is None:
            return ()
        return (
            DeviceParameterSpec("capture_mode", "采集模式", "choice", _constant(sdk, "CaptureMode_Ultra", 4), choices=self._capture_mode_choices()),
            DeviceParameterSpec("exposure_time_3d", "3D曝光时间", "int", 11, 1, 1_000_000, 1, "us"),
            DeviceParameterSpec("exposure_time_2d", "2D曝光时间", "int", 11, 1, 1_000_000, 1, "us"),
            DeviceParameterSpec("projector_brightness", "投影亮度", "int", 240, 0, 255, 1),
            DeviceParameterSpec("projector_color", "投影颜色", "choice", _constant(sdk, "ProjectorColor_Blue", 4), choices=self._projector_color_choices()),
            DeviceParameterSpec("scan_times", "扫描次数", "int", 1, 1, 100, 1),
            DeviceParameterSpec("hdr_exposure_times", "HDR曝光次数", "int", 0, 0, 100, 1),
            DeviceParameterSpec("gain_3d", "3D增益", "float", 0.0, 0.0, 1000.0, 0.1),
            DeviceParameterSpec("gain_2d", "2D增益", "float", 0.0, 0.0, 1000.0, 0.1),
            DeviceParameterSpec("gamma_3d", "3D Gamma", "float", 1.0, 0.0, 10.0, 0.1),
            DeviceParameterSpec("gamma_2d", "2D Gamma", "float", 1.0, 0.0, 10.0, 0.1),
            DeviceParameterSpec("light_contrast_threshold", "光对比阈值", "int", 3, 0, 255, 1),
            DeviceParameterSpec("enable_2d_in_capture", "采集2D图像", "bool", True),
            DeviceParameterSpec("use_projector_capturing_2d_image", "2D使用投影", "bool", True),
            DeviceParameterSpec("transform_to_camera", "点云坐标系", "choice", _constant(sdk, "CameraID_Left", 1), choices=self._camera_frame_choices()),
            DeviceParameterSpec("correspond2d", "输出2D对应", "bool", False),
            DeviceParameterSpec("smooth_sigma", "平滑Sigma", "float", 1.75, 0.0, 100.0, 0.05),
            DeviceParameterSpec("smoothness", "平滑等级", "choice", _constant(sdk, "SmoothnessLevel_Off", 0), choices=self._smoothness_choices()),
            DeviceParameterSpec("confidence_threshold", "置信度阈值", "float", 0.0, 0.0, 1.0, 0.01),
            DeviceParameterSpec("downsample_distance", "降采样距离", "float", 0.0, 0.0, 1000.0, 0.1, "mm"),
            DeviceParameterSpec("noise_removal_distance", "去噪距离", "float", 0.0, 0.0, 1000.0, 0.1, "mm"),
            DeviceParameterSpec("noise_removal_point_number", "去噪点数", "int", 40, 0, 10000, 1),
            DeviceParameterSpec("use_auto_noise_removal", "自动去噪", "bool", True),
            DeviceParameterSpec("use_auto_bilateral_filter", "自动双边滤波", "bool", True),
            DeviceParameterSpec("bilateral_filter_kernal_size", "双边滤波核", "int", 0, 0, 255, 1),
            DeviceParameterSpec("bilateral_filter_depth_sigma", "双边深度Sigma", "float", 0.0, 0.0, 1000.0, 0.1),
            DeviceParameterSpec("bilateral_filter_space_sigma", "双边空间Sigma", "float", 0.0, 0.0, 1000.0, 0.1),
            DeviceParameterSpec("calc_normal", "计算法向", "bool", False),
            DeviceParameterSpec("calc_normal_radius", "法向半径", "int", 5, 0, 1000, 1),
            DeviceParameterSpec("pointcloud_completion", "点云补全", "bool", False),
            DeviceParameterSpec("reflection_filter_threshold", "反光过滤阈值", "int", 0, 0, 1000, 1),
            DeviceParameterSpec("edge_noise_reduction_threshold", "边缘噪声阈值", "int", 2, 0, 1000, 1),
            DeviceParameterSpec("line_scanner_scan_time_ms", "线扫扫描时间", "int", 1000, 1, 600000, 10, "ms"),
            DeviceParameterSpec("line_scanner_exposure_time_us", "线扫曝光", "int", 300, 1, 1_000_000, 10, "us"),
            DeviceParameterSpec("line_scanner_laser_position", "线扫激光位置", "int", 32768, 0, 65535, 1),
            DeviceParameterSpec("line_scanner_min_distance", "线扫最小距离", "float", 0.0, 0.0, 1000000.0, 1.0, "mm"),
            DeviceParameterSpec("line_scanner_max_distance", "线扫最大距离", "float", 0.0, 0.0, 1000000.0, 1.0, "mm"),
            DeviceParameterSpec("line_scanner_brightness_threshold", "线扫亮度阈值", "int", 5, 0, 255, 1),
        )

    def get_parameter_values(self) -> Mapping[str, Any]:
        values: dict[str, Any] = {}
        for spec in self.parameter_specs():
            values[spec.key] = self._params.get(spec.key, getattr(self._options, spec.key, spec.default))
        return values

    def set_parameter_values(self, values: Mapping[str, Any]) -> None:
        if not self.is_connected() or self._options is None:
            raise NotConnectedError("RVC 相机未连接")
        specs = {spec.key: spec for spec in self.parameter_specs()}
        for key, value in values.items():
            if key not in specs:
                continue
            coerced = self._coerce_parameter_value(specs[key], value)
            setattr(self._options, key, coerced)
            self._params[key] = coerced

    def action_specs(self) -> Sequence[DeviceActionSpec]:
        if not self.is_connected() or self._camera is None:
            return ()
        return (
            DeviceActionSpec("toggle_protective_cover", "翻盖开关", "按当前状态打开或关闭翻盖"),
            DeviceActionSpec("reset_protective_cover", "复位翻盖", "复位 RVC 相机保护盖"),
        )

    def run_action(self, key: str) -> None:
        if not self.is_connected() or self._camera is None:
            raise NotConnectedError("RVC 相机未连接")
        if key == "toggle_protective_cover":
            status = self._protective_cover_status_key()
            code = self._close_protective_cover_if_needed() if status in ("open", "opening") else self._open_protective_cover()
        elif key == "reset_protective_cover":
            reset_cover = getattr(self._camera, "ResetProtectiveCover", None)
            if reset_cover is None:
                raise HardwareError("RVC SDK 不支持翻盖复位")
            code = 0 if reset_cover() else -1
        else:
            raise KeyError(key)
        if code != 0:
            raise HardwareError(self._last_error_message() or f"RVC 相机动作失败：{key}")

    def _device_label(self, index: int) -> str:
        info = self._device_info(self._device)
        name = self._first_attr(info, ("name", "model", "cameraName", "type"), f"RVC Device {index}")
        address = self._first_attr(info, ("serialNumber", "serial_number", "sn", "ip", "address"), "")
        return f"{name}@{address}" if address else str(name)

    def _load_device_capture_options(self) -> None:
        load_options = getattr(self._camera, "LoadCaptureOptionParameters", None)
        if load_options is None:
            return
        try:
            ok, options = load_options()
            if ok and options is not None:
                self._options = options
        except Exception:
            return

    def _ensure_supported_capture_mode(self) -> None:
        if self._options is None:
            return
        sdk = self._load_sdk()
        unsupported = {
            _constant(sdk, "CaptureMode_Fast", 1),
            _constant(sdk, "CaptureMode_Normal", 2),
        }
        if getattr(self._options, "capture_mode", None) in unsupported:
            self._options.capture_mode = _constant(sdk, "CaptureMode_Ultra", getattr(self._options, "capture_mode", 4))

    def _fallback_capture_options(self) -> Any:
        sdk = self._load_sdk()
        options = sdk.X2_CaptureOptions()
        options.capture_mode = _constant(sdk, "CaptureMode_Ultra", getattr(options, "capture_mode", 4))
        if hasattr(options, "projector_color"):
            options.projector_color = _constant(sdk, "ProjectorColor_Blue", getattr(options, "projector_color", 4))
        if hasattr(options, "enable_2d_in_capture"):
            options.enable_2d_in_capture = True
        if hasattr(options, "use_projector_capturing_2d_image"):
            options.use_projector_capturing_2d_image = True
        return options

    def _capture_with_mode_fallback(self) -> bool:
        """Match the proven workbench flow: loaded options once, then one clean fallback."""
        original_options = self._options
        failures: list[str] = []
        if original_options is not None:
            try:
                if bool(self._camera.Capture(original_options)):
                    return True
                failures.append(
                    f"loaded {self._mode_label(getattr(original_options, 'capture_mode', None))}: "
                    f"SDK 返回失败 {self._last_error_code()} {self._last_error_message()}".strip()
                )
            except Exception as exc:  # noqa: BLE001
                failures.append(
                    f"loaded {self._mode_label(getattr(original_options, 'capture_mode', None))}: "
                    f"{str(exc).strip() or type(exc).__name__}"
                )

        fallback = self._fallback_capture_options()
        try:
            if bool(self._camera.Capture(fallback)):
                self._options = fallback
                self._params["capture_mode"] = getattr(fallback, "capture_mode", None)
                return True
            failures.append(
                f"fallback {self._mode_label(getattr(fallback, 'capture_mode', None))}: "
                f"SDK 返回失败 {self._last_error_code()} {self._last_error_message()}".strip()
            )
        except Exception as exc:  # noqa: BLE001
            failures.append(
                f"fallback {self._mode_label(getattr(fallback, 'capture_mode', None))}: "
                f"{str(exc).strip() or type(exc).__name__}"
            )

        self._options = original_options
        if failures:
            raise HardwareError("RVC 采集失败：" + "；".join(failures))
        return False

    @staticmethod
    def _mode_label(mode: Any) -> str:
        value = getattr(mode, "value", mode)
        return f"capture_mode={value}"

    def _save_capture_outputs(self, ply_path: Path, sidecars: Mapping[str, Path]) -> dict[str, int]:
        camera = self._camera
        sdk = self._load_sdk()
        point_map = camera.GetPointMap()
        depth_map = camera.GetDepthMap()
        left = _constant(sdk, "CameraID_Left", 0)
        right = _constant(sdk, "CameraID_Right", left)
        left_image = self._capture_2d_image(left)
        right_image = self._capture_2d_image(right)
        gray_image = left_image if left_image.IsValid() else right_image
        rgb_image = right_image if right_image.IsValid() else left_image
        return {
            "cloud": self._bool_code(point_map.IsValid() and point_map.Save(str(ply_path), _constant(sdk, "Millimeter", 1), False)),
            "gray": self._bool_code(gray_image.IsValid() and gray_image.SaveImage(str(sidecars["gray"]))),
            "depth": self._bool_code(depth_map.IsValid() and depth_map.SaveDepthMap(str(sidecars["depth"]), True)),
            "rgb": self._bool_code(rgb_image.IsValid() and rgb_image.SaveImage(str(sidecars["rgb"]))),
        }

    def _capture_2d_image(self, camera_id: Any) -> Any:
        image = self._camera.GetImage(camera_id)
        capture2d = getattr(self._camera, "Capture2D", None)
        if capture2d is None:
            return image
        try:
            capture2d(camera_id, self._options)
        except TypeError:
            capture2d(camera_id)
        except Exception:
            return image
        candidate = self._camera.GetImage(camera_id)
        return candidate if candidate.IsValid() else image

    def _open_protective_cover(self) -> int:
        open_cover = getattr(self._camera, "OpenProtectiveCover", None) if self._camera else None
        if open_cover is None:
            return 0
        try:
            status = self._protective_cover_status_key()
            if status in ("open", "opening"):
                return 0
            if status == "closing":
                time.sleep(0.2)
                status = self._protective_cover_status_key()
                if status in ("open", "opening"):
                    return 0
            return 0 if open_cover() else -1
        except Exception:
            return -1

    def _close_protective_cover_if_needed(self) -> int:
        close_cover = getattr(self._camera, "CloseProtectiveCover", None) if self._camera else None
        if close_cover is None:
            return 0
        try:
            status = self._protective_cover_status_key()
            if status in ("closed", "closing"):
                return 0
            return 0 if close_cover() else -1
        except Exception:
            return -1

    def _protective_cover_status_key(self) -> str:
        get_status = getattr(self._camera, "GetProtectiveCoverStatus", None) if self._camera else None
        if get_status is None:
            return "unknown"
        try:
            ok, status = get_status()
        except Exception:
            return "unknown"
        if not ok:
            return "unknown"
        name = str(getattr(status, "name", status)).lower()
        if name.endswith("_open") or name == "open":
            return "open"
        if name.endswith("_opening") or name == "opening":
            return "opening"
        if name.endswith("_closed") or name == "closed":
            return "closed"
        if name.endswith("_closing") or name == "closing":
            return "closing"
        return "unknown"

    def _capture_mode_choices(self) -> tuple[tuple[Any, str], ...]:
        sdk = self._load_sdk()
        return (
            (_constant(sdk, "CaptureMode_Ultra", 4), "超高精度"),
            (_constant(sdk, "CaptureMode_Robust", 8), "强鲁棒"),
            (_constant(sdk, "CaptureMode_AntiInterReflection", 16), "抗互反射"),
            (_constant(sdk, "CaptureMode_SwingLineScan", 32), "摆动线扫"),
            (_constant(sdk, "CaptureMode_FixedLineScan", 64), "固定线扫"),
            (_constant(sdk, "CaptureMode_LineArrayShift", 128), "线阵平移"),
        )

    def _projector_color_choices(self) -> tuple[tuple[Any, str], ...]:
        sdk = self._load_sdk()
        return (
            (_constant(sdk, "ProjectorColor_None", 0), "关闭"),
            (_constant(sdk, "ProjectorColor_Red", 1), "红"),
            (_constant(sdk, "ProjectorColor_Green", 2), "绿"),
            (_constant(sdk, "ProjectorColor_Blue", 4), "蓝"),
            (_constant(sdk, "ProjectorColor_White", 8), "白"),
        )

    def _camera_frame_choices(self) -> tuple[tuple[Any, str], ...]:
        sdk = self._load_sdk()
        return (
            (_constant(sdk, "CameraID_Left", 1), "左相机"),
            (_constant(sdk, "CameraID_Right", 2), "右相机"),
            (_constant(sdk, "CameraID_Both", 3), "双目"),
        )

    def _smoothness_choices(self) -> tuple[tuple[Any, str], ...]:
        sdk = self._load_sdk()
        return (
            (_constant(sdk, "SmoothnessLevel_Off", 0), "关闭"),
            (_constant(sdk, "SmoothnessLevel_Weak", 1), "弱"),
            (_constant(sdk, "SmoothnessLevel_Normal", 2), "普通"),
            (_constant(sdk, "SmoothnessLevel_Strong", 3), "强"),
        )

    @staticmethod
    def _coerce_parameter_value(spec: DeviceParameterSpec, value: Any) -> Any:
        if spec.value_type == "bool":
            return str(value).strip().lower() in ("1", "true", "yes", "on", "开", "是") if isinstance(value, str) else bool(value)
        if spec.value_type == "int":
            return int(float(value))
        if spec.value_type == "float":
            return float(value)
        if spec.value_type == "choice":
            for raw, label in spec.choices:
                if value == raw or str(value) == str(raw) or str(value) == str(label):
                    return raw
        return value

    @staticmethod
    def _copy_sidecar(source: Path, target: Path) -> None:
        if not source.is_file() or source.stat().st_size <= 0:
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copyfile(source, target)
        except OSError:
            return

    @staticmethod
    def _device_info(device: Any) -> Any:
        get_info = getattr(device, "GetDeviceInfo", None)
        if get_info is None:
            return None
        try:
            ok, info = get_info()
            return info if ok else None
        except Exception:
            return None

    @staticmethod
    def _first_attr(obj: Any, names: Iterable[str], default: Any) -> Any:
        if obj is None:
            return default
        for name in names:
            if hasattr(obj, name):
                value = getattr(obj, name)
                if value not in (None, ""):
                    return value
        return default

    @staticmethod
    def _bool_code(ok: bool) -> int:
        return 0 if ok else -1

    def _last_error_code(self) -> int:
        try:
            return int(self._load_sdk().GetLastError())
        except Exception:
            return -1

    def _last_error_message(self) -> str:
        try:
            return str(self._load_sdk().GetLastErrorMessage())
        except Exception:
            return ""


def _convert_ascii_ply_to_pcd(ply_path: Path, pcd_path: Path) -> None:
    """Convert an ASCII PLY point map in millimetres to ASCII PCD."""
    raw = ply_path.read_bytes()
    header_end = raw.find(b"end_header")
    if header_end < 0:
        raise HardwareError("RVC 输出不是有效 PLY：缺少 end_header")
    line_end = raw.find(b"\n", header_end)
    if line_end < 0:
        raise HardwareError("RVC 输出不是有效 PLY：头部不完整")
    header_text = raw[: line_end + 1].decode("utf-8", errors="ignore")
    lines = [line.strip() for line in header_text.splitlines()]
    if not any(line == "format ascii 1.0" for line in lines):
        raise HardwareError("RVC 输出为非 ASCII PLY，当前系统无法转换为 PCD")

    vertex_count = 0
    properties: list[str] = []
    in_vertex = False
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        if parts[:2] == ["element", "vertex"]:
            vertex_count = int(parts[2])
            in_vertex = True
            continue
        if parts[0] == "element" and parts[1:2] != ["vertex"]:
            in_vertex = False
        if in_vertex and parts[0] == "property" and len(parts) >= 3:
            properties.append(parts[-1])
    if vertex_count <= 0:
        raise HardwareError("RVC PLY 点数为空")

    payload = raw[line_end + 1 :].decode("utf-8", errors="ignore").splitlines()
    payload = [line for line in payload if line.strip()]
    if len(payload) < vertex_count:
        raise HardwareError("RVC PLY 点数据不完整")

    arr = np.loadtxt(payload[:vertex_count], dtype=np.float64)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    field_index = {name: idx for idx, name in enumerate(properties)}
    try:
        xyz = arr[:, [field_index["x"], field_index["y"], field_index["z"]]]
    except KeyError as exc:
        raise HardwareError("RVC PLY 缺少 x/y/z 字段") from exc

    rgb: np.ndarray | None = None
    color_names = ("red", "green", "blue")
    if all(name in field_index for name in color_names):
        rgb = arr[:, [field_index["red"], field_index["green"], field_index["blue"]]].astype(np.uint8)

    pcd_path.parent.mkdir(parents=True, exist_ok=True)
    with pcd_path.open("w", encoding="utf-8", newline="\n") as f:
        if rgb is None:
            f.write("# .PCD v0.7 - Point Cloud Data file format\n")
            f.write("VERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nCOUNT 1 1 1\n")
            f.write(f"WIDTH {len(xyz)}\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS {len(xyz)}\nDATA ascii\n")
            for x, y, z in xyz:
                f.write(f"{x:.9g} {y:.9g} {z:.9g}\n")
            return
        f.write("# .PCD v0.7 - Point Cloud Data file format\n")
        f.write("VERSION 0.7\nFIELDS x y z rgb\nSIZE 4 4 4 4\nTYPE F F F U\nCOUNT 1 1 1 1\n")
        f.write(f"WIDTH {len(xyz)}\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS {len(xyz)}\nDATA ascii\n")
        packed = (
            (rgb[:, 0].astype(np.uint32) << 16)
            | (rgb[:, 1].astype(np.uint32) << 8)
            | rgb[:, 2].astype(np.uint32)
        )
        for (x, y, z), color in zip(xyz, packed):
            f.write(f"{x:.9g} {y:.9g} {z:.9g} {int(color)}\n")
