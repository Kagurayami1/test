from __future__ import annotations

import os
from pathlib import Path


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
SIMULATION_POINT_CLOUD_MAX_POINTS = int(os.environ.get("QIYU_SIM_POINT_CLOUD_MAX_POINTS", "600"))
SIMULATION_POINT_CLOUD_RADIUS_M = float(os.environ.get("QIYU_SIM_POINT_CLOUD_RADIUS_M", "0.012"))

APP_NAME = "邦普工业自动化焊接执行软件"
APP_VERSION = "V1.0.0"
DEFAULT_USER = "admin"

# 真实硬件后端；可用环境变量覆盖，便于替换机器人或相机厂家实现。
DEFAULT_HARDWARE_ROBOT_BACKEND = os.environ.get("QIYU_ROBOT_BACKEND", "rceshi_jaka")
DEFAULT_HARDWARE_CAMERA_BACKEND = os.environ.get("QIYU_CAMERA_BACKEND", "rceshi_vsensor")
DEFAULT_HARDWARE_ROBOT_IP = os.environ.get("QIYU_ROBOT_IP", "192.168.1.10")
DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX = int(os.environ.get("QIYU_CAMERA_DEVICE_INDEX", "0"))


def ensure_runtime_dirs() -> None:
    PATCHED_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    CAPTURED_POINT_CLOUD_DIR.mkdir(parents=True, exist_ok=True)
