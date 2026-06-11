from __future__ import annotations

import os
from pathlib import Path

import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = PROJECT_ROOT / "assets"
SDK_ROOT = PROJECT_ROOT / "sdk"
RUNTIME_ROOT = PROJECT_ROOT / "runtime"
PATCHED_MODEL_DIR = RUNTIME_ROOT / "patched_models"
LOG_DIR = RUNTIME_ROOT / "logs"
# 手眼 T_E_C；与 3d_reconstruction/rceshi/EHMatrix.txt 格式兼容
DEFAULT_HANDEYE_MATRIX_PATH = ASSET_ROOT / "calibration" / "EHMatrix.txt"
# 仿真点云叠加微调（camera_flip / flip / offset_m）；见 docs/点云仿真叠加说明.md
POINT_CLOUD_OVERLAY_CONFIG_PATH = ASSET_ROOT / "calibration" / "point_cloud_overlay.json"
# 任务执行页「拍照保存点云」：固定单文件，每次采集覆盖
CAPTURED_POINT_CLOUD_DIR = RUNTIME_ROOT / "captured_point_clouds"
GLOBAL_CAMERA_CAPTURE_PCD = CAPTURED_POINT_CLOUD_DIR / "global_camera_capture.pcd"
GLOBAL_CAMERA_CAPTURE_RGB = CAPTURED_POINT_CLOUD_DIR / "global_camera_capture_rgb.png"
GLOBAL_CAMERA_CAPTURE_GRAY = CAPTURED_POINT_CLOUD_DIR / "global_camera_capture_gray.bmp"
GLOBAL_CAMERA_CAPTURE_DEPTH = CAPTURED_POINT_CLOUD_DIR / "global_camera_capture_depth.png"
# 工件管理：本地 STL 库与缩略图缓存
WORKPIECE_STL_DIR = PROJECT_ROOT / "resources" / "stl"
WORKPIECE_STL_THUMB_CACHE = RUNTIME_ROOT / "stl_thumbnails"
WORKPIECE_POSES_DIR = RUNTIME_ROOT / "workpiece_poses"
WELD_TORCH_TANGENT_AXIS = "x"
WELD_TRAVEL_ANGLE_DEG = 45.0  # nominal travel-angle target; preview may adapt downward if needed
# 工件预览点云：ASCII PCD 先抽稀再解析，避免详情/大窗卡顿
WORKPIECE_PCD_PREVIEW_MAX_POINTS = int(
    os.environ.get("QIYU_WORKPIECE_PCD_PREVIEW_MAX_POINTS", "60000")
)
def _env_flag(name: str, *, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes")


# 无独显 / 工控机：设 QIYU_SIM_CPU_MODE=1，降低点数与刷新率（仍用核显 OpenGL，不需 NVIDIA）
SIMULATION_CPU_MODE = _env_flag("QIYU_SIM_CPU_MODE")

_pc_max_default = "5000" if SIMULATION_CPU_MODE else "12000"
_pc_read_default = "80000" if SIMULATION_CPU_MODE else "200000"
# 仿真叠加：0 表示读取/显示全部点；绘制见 point_cloud_gl（优先用 GPU VBO，与 MuJoCo 共用 OpenGL 上下文）
SIMULATION_POINT_CLOUD_MAX_POINTS = int(
    os.environ.get("QIYU_SIM_POINT_CLOUD_MAX_POINTS", "0" if not SIMULATION_CPU_MODE else _pc_max_default)
)
SIMULATION_POINT_CLOUD_READ_MAX = int(
    os.environ.get("QIYU_SIM_POINT_CLOUD_READ_MAX", "0" if not SIMULATION_CPU_MODE else _pc_read_default)
)
SIMULATION_POINT_CLOUD_RADIUS_M = float(os.environ.get("QIYU_SIM_POINT_CLOUD_RADIUS_M", "0.001"))
SIMULATION_POINT_CLOUD_GL_POINT_SIZE = float(
    os.environ.get("QIYU_SIM_POINT_CLOUD_GL_POINT_SIZE", "5.0")
)
SIMULATION_POINT_CLOUD_GL_RENDER_MODE = os.environ.get(
    "QIYU_SIM_POINT_CLOUD_GL_RENDER_MODE",
    "points",
).strip().lower()
SIMULATION_POINT_CLOUD_GL_QUAD_RADIUS_M = float(
    os.environ.get("QIYU_SIM_POINT_CLOUD_GL_QUAD_RADIUS_M", "0.0018")
)
SIMULATION_POINT_CLOUD_GL_HALO_SCALE = float(
    os.environ.get("QIYU_SIM_POINT_CLOUD_GL_HALO_SCALE", "2.2")
)
SIMULATION_POINT_CLOUD_GL_HALO_ALPHA = float(
    os.environ.get("QIYU_SIM_POINT_CLOUD_GL_HALO_ALPHA", "0.18")
)
SIMULATION_POINT_CLOUD_GL_DEPTH_TEST = os.environ.get(
    "QIYU_SIM_POINT_CLOUD_GL_DEPTH_TEST",
    "0",
).strip().lower() not in ("0", "false", "no")
SIMULATION_POINT_CLOUD_GL_FORCE_SOLID_COLOR = os.environ.get(
    "QIYU_SIM_POINT_CLOUD_GL_FORCE_SOLID_COLOR",
    "1",
).strip().lower() not in ("0", "false", "no")
# 关闭 GL 时回退 MuJoCo 装饰球（纯 CPU 逐点建 geom，点数必须很少）
SIMULATION_POINT_CLOUD_MUJOCO_FALLBACK_MAX = int(
    os.environ.get(
        "QIYU_SIM_POINT_CLOUD_MUJOCO_FALLBACK_MAX",
        "2000" if SIMULATION_CPU_MODE else "25000",
    )
)
# CPU 模式仍默认开 GL（与 MuJoCo 共用核显）；仅显式 QIYU_SIM_POINT_CLOUD_USE_GL=0 时改用装饰球
SIMULATION_POINT_CLOUD_USE_GL = os.environ.get("QIYU_SIM_POINT_CLOUD_USE_GL", "0").strip().lower() not in (
    "0",
    "false",
    "no",
)
# MuJoCo 仿真区刷新间隔（ms）；CPU 模式略降帧以减轻核显/软渲染压力
SIMULATION_GL_WIDGET_INTERVAL_MS = int(
    os.environ.get(
        "QIYU_SIM_GL_INTERVAL_MS",
        "33" if SIMULATION_CPU_MODE else "16",
    )
)


def _parse_rgb_255(raw: str) -> tuple[float, float, float]:
    parts = [float(x.strip()) for x in raw.split(",")]
    if len(parts) != 3:
        raise ValueError("RGB must be three comma-separated numbers, e.g. 38,224,255")
    return tuple(float(np.clip(v, 0.0, 255.0)) for v in parts)


SIMULATION_POINT_CLOUD_DEFAULT_RGB = _parse_rgb_255(
    os.environ.get("QIYU_SIM_POINT_CLOUD_COLOR", "38,224,255")
)
SIMULATION_POINT_CLOUD_DEFAULT_RGB_01 = tuple(c / 255.0 for c in SIMULATION_POINT_CLOUD_DEFAULT_RGB)

APP_NAME = "邦普工业自动化焊接执行软件"
# 标题栏/窗口图标（由 logo3.png 预裁切导出的 logo_app.png）
APP_LOGO_PATH = PROJECT_ROOT / "resources" / "icons" / "logo_app.png"
APP_VERSION = "V1.0.0"
DEFAULT_USER = "admin"
# 与实机（节卡 JAKA A5）及启动时自动加载的 MuJoCo 模型一致
DEFAULT_SIM_MODEL_KEY = "jaka_A5_rvbust"

# 真实硬件后端；可用环境变量覆盖，便于替换机器人或相机厂家实现。
DEFAULT_HARDWARE_ROBOT_BACKEND = os.environ.get("QIYU_ROBOT_BACKEND", "rceshi_jaka")
DEFAULT_HARDWARE_CAMERA_BACKEND = os.environ.get("QIYU_CAMERA_BACKEND", "rvc")
DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND = os.environ.get(
    "QIYU_DEVICE_CAMERA_BACKEND",
    os.environ.get("QIYU_CAMERA_BACKEND", "rvc"),
)
DEFAULT_HARDWARE_ROBOT_IP = os.environ.get("QIYU_ROBOT_IP", "192.168.1.10")
DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX = int(os.environ.get("QIYU_CAMERA_DEVICE_INDEX", "0"))

# JAKA 示教器“安全设置/关节限位”页读取的实机命令限位，单位：deg。
# 下发真实关节路径前会按这些范围选择 +/-360 等效角并做越界保护。
REAL_ROBOT_JOINT_COMMAND_LIMITS_DEG = (
    (-360.0, 360.0),
    (-85.0, 265.0),
    (-175.0, 175.0),
    (-85.0, 265.0),
    (-360.0, 360.0),
    (-190.0, 10.0),
)


def ensure_runtime_dirs() -> None:
    PATCHED_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    CAPTURED_POINT_CLOUD_DIR.mkdir(parents=True, exist_ok=True)
    WORKPIECE_STL_DIR.mkdir(parents=True, exist_ok=True)
    WORKPIECE_STL_THUMB_CACHE.mkdir(parents=True, exist_ok=True)
    WORKPIECE_POSES_DIR.mkdir(parents=True, exist_ok=True)
